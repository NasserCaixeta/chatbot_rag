from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from chatbot_rag.auth.dependencies import CurrentUser, SessionDependency
from chatbot_rag.conversations.schemas import (
    ConversationPage,
    ConversationRead,
    MessagePage,
    MessageRead,
)
from chatbot_rag.conversations.service import (
    create_conversation,
    get_owned_conversation,
    list_messages,
    list_owned_conversations,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
async def create(user: CurrentUser, session: SessionDependency) -> ConversationRead:
    return ConversationRead.model_validate(await create_conversation(session, user.id))


@router.get("", response_model=ConversationPage)
async def list_conversations(
    user: CurrentUser,
    session: SessionDependency,
    cursor: datetime | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> ConversationPage:
    rows = await list_owned_conversations(session, user.id, cursor=cursor, limit=limit)
    has_more = len(rows) > limit
    items = rows[:limit]
    return ConversationPage(
        items=[ConversationRead.model_validate(item) for item in items],
        next_cursor=items[-1].updated_at if has_more else None,
    )


@router.get("/{conversation_id}", response_model=ConversationRead)
async def detail(
    conversation_id: UUID,
    user: CurrentUser,
    session: SessionDependency,
) -> ConversationRead:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="conversation not found")
    return ConversationRead.model_validate(conversation)


@router.get("/{conversation_id}/messages", response_model=MessagePage)
async def history(
    conversation_id: UUID,
    user: CurrentUser,
    session: SessionDependency,
    cursor: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
) -> MessagePage:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="conversation not found")
    rows = await list_messages(session, conversation.id, cursor=cursor, limit=limit)
    has_more = len(rows) > limit
    items = rows[:limit]
    return MessagePage(
        items=[MessageRead.model_validate(item) for item in items],
        next_cursor=items[-1].created_at if has_more else None,
    )

