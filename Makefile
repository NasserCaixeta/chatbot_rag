.PHONY: setup up down migrate admin test test-integration evaluate lint

setup:
	cp -n .env.example .env || true
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

migrate:
	docker compose exec api alembic upgrade head

admin:
	docker compose exec api python scripts/create_admin.py

test:
	UV_CACHE_DIR=.uv-cache uv run pytest tests/unit tests/contract -v

test-integration:
	UV_CACHE_DIR=.uv-cache uv run pytest tests/integration -v

evaluate:
	UV_CACHE_DIR=.uv-cache uv run pytest tests/evaluation -v

lint:
	git diff --check
	UV_CACHE_DIR=.uv-cache uv run python -m compileall -q src tests scripts
