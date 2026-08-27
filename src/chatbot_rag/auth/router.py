from fastapi import APIRouter, HTTPException, status

from chatbot_rag.auth.dependencies import AdminUser, CurrentUser, SessionDependency
from chatbot_rag.auth.schemas import (
    AdminCreateRequest,
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserRead,
)
from chatbot_rag.auth.security import hash_password, verify_password
from chatbot_rag.auth.service import (
    EmailAlreadyRegistered,
    InvalidCredentials,
    authenticate,
    create_user,
    issue_tokens,
    revoke_refresh_token,
    rotate_refresh_token,
)
from chatbot_rag.models import UserRole

auth_router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])
admin_router = APIRouter(prefix="/admin/users", tags=["admin"])


@auth_router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, session: SessionDependency) -> UserRead:
    try:
        return UserRead.model_validate(await create_user(session, request))
    except EmailAlreadyRegistered:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already registered") from None


@auth_router.post("/login", response_model=TokenPair)
async def login(request: LoginRequest, session: SessionDependency) -> TokenPair:
    try:
        user = await authenticate(session, request.email, request.password)
    except InvalidCredentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials") from None
    return await issue_tokens(session, user)


@auth_router.post("/refresh", response_model=TokenPair)
async def refresh(request: RefreshRequest, session: SessionDependency) -> TokenPair:
    try:
        return await rotate_refresh_token(session, request.refresh_token)
    except InvalidCredentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid refresh token") from None


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: RefreshRequest, session: SessionDependency) -> None:
    await revoke_refresh_token(session, request.refresh_token)


@users_router.get("/me", response_model=UserRead)
async def current_profile(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@users_router.patch("/me", response_model=UserRead)
async def update_profile(
    request: ProfileUpdateRequest,
    user: CurrentUser,
    session: SessionDependency,
) -> UserRead:
    if request.name is not None:
        user.name = request.name
    if request.education_level is not None:
        user.education_level = request.education_level
    await session.commit()
    await session.refresh(user)
    return UserRead.model_validate(user)


@users_router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    request: PasswordChangeRequest,
    user: CurrentUser,
    session: SessionDependency,
) -> None:
    if not verify_password(request.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="current password is incorrect")
    user.password_hash = hash_password(request.new_password)
    await session.commit()


@admin_router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_admin(
    request: AdminCreateRequest,
    _admin: AdminUser,
    session: SessionDependency,
) -> UserRead:
    try:
        return UserRead.model_validate(await create_user(session, request, role=UserRole.ADMIN))
    except EmailAlreadyRegistered:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already registered") from None
