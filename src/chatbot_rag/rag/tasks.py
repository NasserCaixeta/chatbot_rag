import re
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
from chatbot_rag.providers.contracts import EmbeddingProvider, LLMProvider
from chatbot_rag.rag.citations import add_fallback_citation, validate_citations
from chatbot_rag.rag.overviews import build_canonical_overview
from chatbot_rag.rag.prompts import build_generation_request, insufficiency_message
from chatbot_rag.rag.retrieval import retrieve
from chatbot_rag.vector_store import QdrantVectorStore
from chatbot_rag.worker_runtime import run_async_task


async def run_chat(job_id: UUID, *, embeddings: EmbeddingProvider, llm: LLMProvider,
                   store: QdrantVectorStore) -> bool:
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
            evidence = await retrieve(question.content, embeddings, store)
            if not evidence:
                answer_text = insufficiency_message(question.language)
                citations = []
                provider_name, model_name = "system", "no-evidence"
            else:
                overview = build_canonical_overview(question.content, evidence, question.language)
                if overview is not None:
                    answer_text = overview
                    cited_ids = re.findall(r"\[([^\]]+)\]", overview)
                    citations = validate_citations(cited_ids, evidence)
                    provider_name, model_name = "system", "canonical-overview"
                else:
                    history = list((await session.scalars(
                        select(Message).where(Message.conversation_id == conversation.id,
                                              Message.id != question.id)
                        .order_by(Message.created_at.desc()).limit(4))).all())
                    contextual_question = "\n".join(
                        [f"Previous {item.role.value}: {item.content[:800]}" for item in reversed(history)]
                        + [f"Current question: {question.content}"])
                    generated = await llm.generate(build_generation_request(
                        contextual_question, evidence, user.education_level, question.language))
                    generated = add_fallback_citation(generated, evidence)
                    cited_ids = re.findall(r"\[([^\]]+)\]", generated)
                    validate_citations(cited_ids, evidence)
                    citations = validate_citations([item.point_id for item in evidence], evidence)
                    answer_text = generated
                    provider_name, model_name = llm.name, llm.model_name
            assistant = Message(conversation_id=conversation.id, response_to_message_id=question.id,
                                role=MessageRole.ASSISTANT, content=answer_text,
                                language=question.language, status=JobStatus.COMPLETED,
                                provider=provider_name, model=model_name,
                                sources=[item.model_dump() for item in citations],
                                completed_at=datetime.now(UTC))
            session.add(assistant)
            question.status = JobStatus.COMPLETED
            question.completed_at = datetime.now(UTC)
            await session.commit()
            await complete_job(session, job_id, {"message_id": str(assistant.id),
                                                "answer": answer_text,
                                                "sources": [item.model_dump() for item in citations]})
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
            return await run_chat(UUID(job_id), embeddings=create_embedding_provider(),
                                  llm=create_llm_provider(), store=store)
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
