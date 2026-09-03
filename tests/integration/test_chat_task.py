import pytest
from sqlalchemy import select

from chatbot_rag.db import SessionFactory
from chatbot_rag.models import (Conversation, EducationLevel, Job, JobStatus, JobType,
                                Message, MessageRole, User, UserRole)
from chatbot_rag.rag.tasks import run_chat


class EmptyStore:
    async def search(self, vector, *, limit=12):
        return []


class FakeEmbeddings:
    dimension = 3
    model_name = "fake"

    async def embed_query(self, text):
        return [1.0, 0.0, 0.0]


class ForbiddenLLM:
    name = "forbidden"
    model_name = "forbidden"

    async def generate(self, request):
        raise AssertionError("LLM must not be called without evidence")


class ForbiddenEmbeddings:
    dimension = 3
    model_name = "forbidden"

    async def embed_query(self, text):
        raise AssertionError("embeddings must not be called for an out-of-scope question")


@pytest.mark.asyncio
async def test_no_evidence_completes_with_grounded_refusal(clean_database) -> None:
    async with SessionFactory() as session:
        user = User(name="Helena", email="h@x.test", password_hash="x", role=UserRole.STUDENT,
                    education_level=EducationLevel.HIGH_SCHOOL)
        session.add(user)
        await session.flush()
        conversation = Conversation(user_id=user.id)
        session.add(conversation)
        await session.flush()
        question = Message(conversation_id=conversation.id, role=MessageRole.USER,
                           content="Quem foi Sólon?", language="pt", status=JobStatus.PENDING,
                           sources=[])
        session.add(question)
        await session.flush()
        job = Job(type=JobType.CHAT, status=JobStatus.PENDING, owner_id=user.id, resource_id=question.id)
        session.add(job)
        await session.commit()
        job_id, question_id = job.id, question.id

    assert await run_chat(job_id, embeddings=FakeEmbeddings(), llm=ForbiddenLLM(), store=EmptyStore())
    async with SessionFactory() as session:
        answer = await session.scalar(select(Message).where(Message.response_to_message_id == question_id))
        persisted_job = await session.get(Job, job_id)
        assert answer is not None
        assert "evidência suficiente" in answer.content
        assert answer.sources == []
        assert persisted_job.status == JobStatus.COMPLETED


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question_content",
    [
        "Quem foi Julio Cocielo do Canal Canalha?",
        "Crie um script de Python que imprime Grécia Antiga",
    ],
)
async def test_out_of_scope_question_is_rejected_before_retrieval(
    clean_database,
    question_content: str,
) -> None:
    async with SessionFactory() as session:
        user = User(name="Helena", email="scope@x.test", password_hash="x",
                    role=UserRole.STUDENT, education_level=EducationLevel.HIGH_SCHOOL)
        session.add(user)
        await session.flush()
        conversation = Conversation(user_id=user.id)
        session.add(conversation)
        await session.flush()
        question = Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=question_content,
            language="pt",
            status=JobStatus.PENDING,
            sources=[],
        )
        session.add(question)
        await session.flush()
        job = Job(type=JobType.CHAT, status=JobStatus.PENDING, owner_id=user.id,
                  resource_id=question.id)
        session.add(job)
        await session.commit()
        job_id, question_id = job.id, question.id

    assert await run_chat(
        job_id,
        embeddings=ForbiddenEmbeddings(),
        llm=ForbiddenLLM(),
        store=EmptyStore(),
    )
    async with SessionFactory() as session:
        answer = await session.scalar(
            select(Message).where(Message.response_to_message_id == question_id)
        )
        assert answer is not None
        assert "fora do escopo" in answer.content
        assert answer.model == "out-of-scope"
        assert answer.rag_route == "out-of-scope"
        assert answer.sources == []
