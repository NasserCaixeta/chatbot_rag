import os
import subprocess
import sys


def test_initial_migration_creates_each_postgres_enum_once() -> None:
    environment = {
        **os.environ,
        "RAG_DATABASE_URL": "postgresql+asyncpg://rag:rag@localhost:5432/rag",
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )

    assert result.stdout.count("CREATE TYPE user_role") == 1
    assert result.stdout.count("CREATE TYPE job_status") == 1
