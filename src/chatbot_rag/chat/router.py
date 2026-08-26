from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, status
from redis.asyncio import Redis

from chatbot_rag.auth.dependencies import CurrentUser, SessionDependency
from chatbot_rag.celery_app import celery_app
from chatbot_rag.chat.schemas import AcceptedJob, QuestionCreate
from chatbot_rag.config import get_settings
from chatbot_rag.conversations.service import get_owned_conversation
from chatbot_rag.idempotency.errors import IdempotencyConflict, InvalidIdempotencyKey
from chatbot_rag.idempotency.fingerprint import request_fingerprint
from chatbot_rag.idempotency.service import IdempotencyService
from chatbot_rag.models import Job, JobStatus, JobType, Message, MessageRole
from chatbot_rag.rag.prompts import detect_language

router = APIRouter(prefix="/conversations", tags=["chat"])


@router.post("/{conversation_id}/messages", response_model=AcceptedJob,
             status_code=status.HTTP_202_ACCEPTED)
async def ask(conversation_id: UUID, request: QuestionCreate, user: CurrentUser,
              session: SessionDependency,
              idempotency_key: Annotated[str, Header(alias="Idempotency-Key")]) -> AcceptedJob:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="conversation not found")
    fingerprint = request_fingerprint({"conversation_id": str(conversation_id), "question": request.question})

    async def create(session):
        message = Message(conversation_id=conversation_id, role=MessageRole.USER,
                          content=request.question.strip(), language=detect_language(request.question),
                          status=JobStatus.PENDING, sources=[])
        session.add(message)
        await session.flush()
        job = Job(type=JobType.CHAT, status=JobStatus.PENDING, owner_id=user.id, resource_id=message.id)
        session.add(job)
        await session.flush()
        return job, {"resource_id": str(message.id)}

    redis = Redis.from_url(get_settings().redis_cache_url, decode_responses=True)
    try:
        result = await IdempotencyService(redis).execute(
            session, user_id=user.id, operation="chat.create", key=idempotency_key,
            fingerprint=fingerprint, create=create)
    except IdempotencyConflict:
        raise HTTPException(status_code=409, detail="idempotency key payload mismatch") from None
    except InvalidIdempotencyKey:
        raise HTTPException(status_code=422, detail="invalid idempotency key") from None
    finally:
        await redis.aclose()
    if not result.replayed:
        celery_app.send_task("chatbot_rag.rag.tasks.process_chat", args=[str(result.job_id)])
    return AcceptedJob(job_id=result.job_id, resource_id=UUID(result.result_reference["resource_id"]))

