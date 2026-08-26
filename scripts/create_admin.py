#!/usr/bin/env python3
import asyncio
import getpass

from sqlalchemy import select

from chatbot_rag.auth.security import hash_password
from chatbot_rag.db import SessionFactory, dispose_engine
from chatbot_rag.models import EducationLevel, User, UserRole


def normalize_email(value: str) -> str:
    return value.strip().casefold()


async def create_admin(name: str, email: str, password: str) -> User:
    normalized_name = name.strip()
    normalized_email = normalize_email(email)
    if not normalized_name:
        raise ValueError("name cannot be empty")
    if "@" not in normalized_email:
        raise ValueError("invalid email")
    if len(password) < 12:
        raise ValueError("password must contain at least 12 characters")

    async with SessionFactory() as session:
        existing = await session.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            raise ValueError("email is already registered")
        admin = User(
            name=normalized_name,
            email=normalized_email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            education_level=EducationLevel.UNIVERSITY,
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        return admin


async def _run() -> None:
    name = input("Nome do administrador: ")
    email = input("E-mail do administrador: ")
    password = getpass.getpass("Senha (mínimo de 12 caracteres): ")
    confirmation = getpass.getpass("Confirme a senha: ")
    if password != confirmation:
        raise ValueError("password confirmation does not match")
    admin = await create_admin(name, email, password)
    print(f"Administrador criado: {admin.email}")


async def _entrypoint() -> None:
    try:
        await _run()
    finally:
        await dispose_engine()


def main() -> None:
    try:
        asyncio.run(_entrypoint())
    except ValueError as error:
        raise SystemExit(f"Erro: {error}") from error


if __name__ == "__main__":
    main()
