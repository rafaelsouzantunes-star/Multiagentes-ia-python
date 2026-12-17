.PHONY: lint format typecheck test test-live up down web-dev

WEB = npm --prefix apps/chat-web

lint:
	uv run ruff check .
	uv run ruff format --check .
	$(WEB) run lint

format:
	uv run ruff format .
	uv run ruff check --fix .
	$(WEB) run format

typecheck:
	uv run mypy packages/agents_common/src services/orchestrator/src services/security_agent/src services/commercial_agent/src
	$(WEB) run typecheck

test:
	uv run pytest
	$(WEB) test

test-live:
	uv run pytest -m live

up:
	docker compose up --build -d

down:
	docker compose down

web-dev:
	$(WEB) run dev
