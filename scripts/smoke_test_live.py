#!/usr/bin/env python3
import argparse
import asyncio
import getpass
import os
import time
from uuid import uuid4

import httpx


QUESTIONS = (
    "O que era uma pólis na Grécia Antiga?",
    "Quem podia participar da democracia ateniense?",
    "Como funcionava a educação espartana?",
    "O que mudou com Alexandre e o período helenístico?",
)
OUT_OF_SCOPE = "Qual é a população atual de Atenas?"


class ApiClient:
    def __init__(self, client: httpx.AsyncClient, email: str, password: str) -> None:
        self.client = client
        self.email = email
        self.password = password
        self.tokens: dict[str, str] = {}

    async def login(self) -> None:
        response = await self.client.post(
            "/api/v1/auth/login", json={"email": self.email, "password": self.password}
        )
        response.raise_for_status()
        self.tokens = response.json()

    async def request(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {**kwargs.pop("headers", {}), "Authorization": f"Bearer {self.tokens['access_token']}"}
        response = await self.client.request(method, path, headers=headers, **kwargs)
        if response.status_code != 401:
            return response
        refresh = await self.client.post(
            "/api/v1/auth/refresh", json={"refresh_token": self.tokens["refresh_token"]}
        )
        refresh.raise_for_status()
        self.tokens = refresh.json()
        headers["Authorization"] = f"Bearer {self.tokens['access_token']}"
        return await self.client.request(method, path, headers=headers, **kwargs)


async def wait_for_job(
    api: ApiClient, job_id: str, *, timeout: float | None = None
) -> tuple[dict, float]:
    timeout = timeout or float(os.getenv("RAG_SMOKE_JOB_TIMEOUT", "300"))
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        response = await api.request("GET", f"/api/v1/jobs/{job_id}")
        response.raise_for_status()
        job = response.json()
        if job["status"] == "completed":
            return job, time.monotonic() - started
        if job["status"] == "failed":
            raise RuntimeError(f"job {job_id} failed: {job['error']}")
        await asyncio.sleep(2)
    raise TimeoutError(f"job {job_id} exceeded {timeout:.0f}s")


async def ask(api: ApiClient, conversation_id: str, question: str) -> tuple[dict, float]:
    response = await api.request(
        "POST",
        f"/api/v1/conversations/{conversation_id}/messages",
        headers={"Idempotency-Key": f"smoke-{uuid4()}"},
        json={"question": question},
    )
    response.raise_for_status()
    return await wait_for_job(api, response.json()["job_id"])


async def main(*, questions: tuple[str, ...] = QUESTIONS, include_out_of_scope: bool = True) -> None:
    base_url = os.getenv("RAG_BASE_URL", "http://localhost:8000")
    email = os.getenv("RAG_STUDENT_EMAIL", "estudante@grecia.local")
    password = os.getenv("RAG_STUDENT_PASSWORD") or getpass.getpass("Senha do estudante: ")
    async with httpx.AsyncClient(base_url=base_url, timeout=60) as client:
        registration = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Estudante Local",
                "email": email,
                "password": password,
                "education_level": "high_school",
            },
        )
        if registration.status_code not in (201, 409):
            registration.raise_for_status()
        api = ApiClient(client, email, password)
        await api.login()

        conversation = await api.request("POST", "/api/v1/conversations")
        conversation.raise_for_status()
        conversation_id = conversation.json()["id"]
        for question in questions:
            job, elapsed = await ask(api, conversation_id, question)
            result = job["result"] or {}
            titles = [source["title"] for source in result.get("sources", [])]
            print(f"\nPERGUNTA: {question}")
            print(
                f"TEMPO: {elapsed:.1f}s | ROTA: {result.get('rag_route')} | "
                f"MODELO: {result.get('model')} | FONTES: {titles}"
            )
            print(f"RESPOSTA: {result.get('answer')}", flush=True)

        if include_out_of_scope:
            outside_conversation = await api.request("POST", "/api/v1/conversations")
            outside_conversation.raise_for_status()
            job, elapsed = await ask(api, outside_conversation.json()["id"], OUT_OF_SCOPE)
            result = job["result"] or {}
            print(f"\nFORA DO ESCOPO: {OUT_OF_SCOPE}")
            print(f"TEMPO: {elapsed:.1f}s | FONTES: {result.get('sources', [])}")
            print(f"RESPOSTA: {result.get('answer')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Executa perguntas reais no chatbot local.")
    parser.add_argument("--question", action="append", help="Pergunta específica; pode ser repetida.")
    parser.add_argument("--skip-out-of-scope", action="store_true")
    args = parser.parse_args()
    asyncio.run(
        main(
            questions=tuple(args.question) if args.question else QUESTIONS,
            include_out_of_scope=not args.skip_out_of_scope,
        )
    )
