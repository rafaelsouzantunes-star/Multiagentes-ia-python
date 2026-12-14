.PHONY: lint format typecheck test test-live up down

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check --fix .

typecheck:
	uv run mypy packages/agents_common/src services/orchestrator/src services/security_agent/src services/commercial_agent/src

test:
	uv run pytest

test-live:
	uv run pytest -m live

up:
	docker compose up --build -d

down:
	docker compose down
