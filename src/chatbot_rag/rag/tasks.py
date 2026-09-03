import re
import time
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from chatbot_rag.celery_app import celery_app
from chatbot_rag.db import SessionFactory
from chatbot_rag.jobs.service import (
    claim_job,
    complete_job,
    fail_job,
    retry_delay_seconds,
    schedule_job_retry,
)
from chatbot_rag.models import Conversation, Job, JobStatus, Message, MessageRole, User
from chatbot_rag.observability import GENERATION_DURATION
from chatbot_rag.providers.contracts import EmbeddingProvider, LLMProvider
from chatbot_rag.rag.citations import (
    add_fallback_citation,
    strip_citation_markers,
    validate_citations,
)
from chatbot_rag.rag.prompts import (
    build_deep_generation_request,
    build_generation_request,
    expand_deep_citation_aliases,
    insufficiency_message,
)
from chatbot_rag.rag.retrieval import retrieve, retrieve_deep
from chatbot_rag.rag.routing import RagRoute, classify_rag_route
from chatbot_rag.rag.scope import is_in_scope, out_of_scope_message
from chatbot_rag.vector_store import QdrantVectorStore
from chatbot_rag.worker_runtime import run_async_task


async def run_chat(job_id: UUID, *, embeddings: EmbeddingProvider, llm: LLMProvider,
                   store: QdrantVectorStore, deep_llm: LLMProvider | None = None) -> bool:
    async with SessionFactory() as session:
        job = await claim_job(session, job_id)
        if job is None:
            return False
        question = await session.get(Message, job.resource_id)
        if question is None:
            await fail_job(session, job_id, "question not found")
            return False
        conversation = await session.get(Conversation, question.conversation_id)
        user = await session.get(User, conversation.user_id) if conversation else None
        if conversation is None or user is None:
            await fail_job(session, job_id, "conversation not found")
            return False
        try:
            question.status = JobStatus.PROCESSING
            await session.commit()
            rag_route = classify_rag_route(question.content)
            history = list((await session.scalars(
                select(Message).where(Message.conversation_id == conversation.id,
                                      Message.id != question.id)
                .order_by(Message.created_at.desc()).limit(4))).all())
            previous_context = "\n".join(item.content[:800] for item in reversed(history))
            in_scope = is_in_scope(question.content, previous_context)
            effective_route = rag_route.value if in_scope else "out-of-scope"
            evidence = []
            generation_duration_ms = 0
            if not in_scope:
                answer_text = out_of_scope_message(question.language)
                citations = []
                provider_name, model_name = "system", "out-of-scope"
            else:
                evidence = (
                    await retrieve_deep(question.content, embeddings, store)
                    if rag_route is RagRoute.DEEP
                    else await retrieve(question.content, embeddings, store)
                )
            if in_scope and not evidence:
                answer_text = insufficiency_message(question.language)
                citations = []
                provider_name, model_name = "system", "no-evidence"
            elif in_scope:
                contextual_question = "\n".join(
                    [f"Previous {item.role.value}: {item.content[:800]}" for item in reversed(history)]
                    + [f"Current question: {question.content}"])
                selected_llm = (deep_llm or llm) if rag_route is RagRoute.DEEP else llm
                request = (
                    build_deep_generation_request(
                        contextual_question, evidence, user.education_level, question.language
                    )
                    if rag_route is RagRoute.DEEP
                    else build_generation_request(
                        contextual_question, evidence, user.education_level, question.language
                    )
                )
                generation_started = time.perf_counter()
                generated = await selected_llm.generate(request)
                generation_duration = time.perf_counter() - generation_started
                GENERATION_DURATION.labels(
                    f"{selected_llm.name}:{rag_route.value}"
                ).observe(generation_duration)
                generation_duration_ms = round(generation_duration * 1000)
                if rag_route is RagRoute.DEEP:
                    generated = expand_deep_citation_aliases(generated, evidence)
                generated = add_fallback_citation(generated, evidence)
                cited_ids = re.findall(r"\[([^\]]+)\]", generated)
                validate_citations(cited_ids, evidence)
                citations = validate_citations([item.point_id for item in evidence], evidence)
                answer_text = strip_citation_markers(generated, cited_ids)
                provider_name, model_name = selected_llm.name, selected_llm.model_name
            assistant = Message(conversation_id=conversation.id, response_to_message_id=question.id,
                                role=MessageRole.ASSISTANT, content=answer_text,
                                language=question.language, status=JobStatus.COMPLETED,
                                provider=provider_name, model=model_name,
                                rag_route=effective_route,
                                generation_duration_ms=generation_duration_ms,
                                sources=[item.model_dump() for item in citations],
                                completed_at=datetime.now(UTC))
            session.add(assistant)
            question.status = JobStatus.COMPLETED
            question.completed_at = datetime.now(UTC)
            await session.commit()
            await complete_job(session, job_id, {"message_id": str(assistant.id),
                                                "answer": answer_text,
                                                "sources": [item.model_dump() for item in citations],
                                                "rag_route": effective_route,
                                                "provider": provider_name,
                                                "model": model_name,
                                                "generation_duration_ms": generation_duration_ms})
            return True
        except Exception:
            await session.rollback()
            question.status = JobStatus.FAILED
            await session.commit()
            await fail_job(session, job_id, "chat processing failed")
            raise


async def _prepare_chat_retry(job_id: UUID, delay: float) -> None:
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or not await schedule_job_retry(session, job_id, delay_seconds=delay):
            return
        question = await session.get(Message, job.resource_id)
        if question is not None:
            question.status = JobStatus.PENDING
            question.completed_at = None
            await session.commit()


@celery_app.task(bind=True, name="chatbot_rag.rag.tasks.process_chat", max_retries=3)
def process_chat(self, job_id: str) -> bool:
    from chatbot_rag.providers.factory import create_embedding_provider, create_llm_provider

    async def execute() -> bool:
        store = QdrantVectorStore()
        try:
            return await run_chat(
                UUID(job_id),
                embeddings=create_embedding_provider(),
                llm=create_llm_provider(),
                deep_llm=create_llm_provider(deep=True),
                store=store,
            )
        finally:
            await store.close()
    try:
        return run_async_task(execute())
    except Exception as error:
        if self.request.retries >= self.max_retries:
            raise
        delay = retry_delay_seconds(self.request.retries + 1)
        run_async_task(_prepare_chat_retry(UUID(job_id), delay))
        raise self.retry(exc=error, countdown=delay) from error
