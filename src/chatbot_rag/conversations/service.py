from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from chatbot_rag.models import Conversation, Message


async def create_conversation(session: AsyncSession, user_id: UUID) -> Conversation:
    conversation = Conversation(user_id=user_id)
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return conversation


async def get_owned_conversation(
    session: AsyncSession,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation | None:
    return await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )


async def list_owned_conversations(
    session: AsyncSession,
    user_id: UUID,
    *,
    cursor: datetime | None,
    limit: int,
) -> list[Conversation]:
    query: Select[tuple[Conversation]] = select(Conversation).where(Conversation.user_id == user_id)
    if cursor is not None:
        query = query.where(Conversation.updated_at < cursor)
    query = query.order_by(Conversation.updated_at.desc()).limit(limit + 1)
    return list((await session.scalars(query)).all())


async def list_messages(
    session: AsyncSession,
    conversation_id: UUID,
    *,
    cursor: datetime | None,
    limit: int,
) -> list[Message]:
    query: Select[tuple[Message]] = select(Message).where(Message.conversation_id == conversation_id)
    if cursor is not None:
        query = query.where(Message.created_at > cursor)
    query = query.order_by(Message.created_at.asc()).limit(limit + 1)
    return list((await session.scalars(query)).all())

