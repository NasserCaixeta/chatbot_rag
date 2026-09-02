#!/usr/bin/env python3
import argparse
import asyncio
import getpass
import hashlib
import mimetypes
import os
from pathlib import Path

import httpx


def corpus_files(directory: Path) -> list[Path]:
    supported = {".pdf", ".docx", ".txt", ".md", ".markdown", ".html", ".htm"}
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.casefold() in supported)


async def load_corpus(
    *, base_url: str, email: str, password: str, directory: Path, timeout_seconds: int
) -> None:
    async with httpx.AsyncClient(base_url=base_url, timeout=60) as client:
        login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        login.raise_for_status()
        tokens = login.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        async def authenticated_get(path: str) -> httpx.Response:
            nonlocal tokens, headers
            response = await client.get(path, headers=headers)
            if response.status_code != 401:
                return response
            refresh = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": tokens["refresh_token"]},
            )
            refresh.raise_for_status()
            tokens = refresh.json()
            headers = {"Authorization": f"Bearer {tokens['access_token']}"}
            return await client.get(path, headers=headers)

        jobs: dict[str, str] = {}

        for path in corpus_files(directory):
            content = path.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            response = await client.post(
                "/api/v1/admin/documents",
                headers={**headers, "Idempotency-Key": f"corpus-{digest}"},
                files={"file": (path.name, content, mimetypes.guess_type(path.name)[0])},
            )
            response.raise_for_status()
            jobs[response.json()["job_id"]] = path.name
            print(f"enviado  {path.name}  job={response.json()['job_id']}", flush=True)

        deadline = asyncio.get_running_loop().time() + timeout_seconds
        pending = dict(jobs)
        while pending and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(2)
            for job_id, filename in list(pending.items()):
                response = await authenticated_get(f"/api/v1/jobs/{job_id}")
                response.raise_for_status()
                job = response.json()
                if job["status"] == "completed":
                    print(f"indexado {filename}  resultado={job['result']}", flush=True)
                    pending.pop(job_id)
                elif job["status"] == "failed":
                    raise RuntimeError(f"falha em {filename}: {job['error']}")
        if pending:
            raise TimeoutError(f"tempo esgotado; jobs pendentes: {list(pending.values())}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Carrega o corpus Markdown pela API idempotente.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--email", default="admin@grecia.local")
    parser.add_argument("--directory", type=Path, default=Path("corpus/ready"))
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    password = os.getenv("RAG_ADMIN_PASSWORD") or getpass.getpass("Senha do administrador: ")
    asyncio.run(
        load_corpus(
            base_url=args.base_url,
            email=args.email,
            password=password,
            directory=args.directory,
            timeout_seconds=args.timeout,
        )
    )


if __name__ == "__main__":
    main()
