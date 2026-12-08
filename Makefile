.DEFAULT_GOAL := help
.PHONY: help install lint format typecheck test check up down psql data db test-db test-slow eval docs docs-build figures cli-docs serve ui-install ui-dev ui-build ui-check

# Local secrets (gitignored), e.g. OPENAI_API_KEY=sk-...; exported to every recipe.
-include .env
export

PORT ?= 8090
# The agent uses OpenAI when OPENAI_API_KEY is set, otherwise a local Ollama model.
# Override with e.g. `make serve LLM_PROVIDER=ollama LLM_MODEL=qwen3:8b`.
LLM_PROVIDER ?= $(if $(OPENAI_API_KEY),openai,ollama)
LLM_MODEL ?= $(if $(filter openai,$(LLM_PROVIDER)),gpt-4.1-mini,qwen3:8b)

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Install Python deps and git hooks
	uv sync
	uv run pre-commit install

lint: ## Ruff lint + format check
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint and format
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## mypy (strict)
	uv run mypy

test: ## Unit tests (no services needed)
	uv run pytest -m "not db and not slow"

test-slow: ## Slow model smoke tests (ARIMA, Prophet, TFT)
	uv run pytest -m slow -p no:warnings

eval: ## Live agent evaluation on the question bank (set F2F_LLM_* to choose the model)
	uv run pytest evals -m eval -p no:warnings -v

test-db: ## Integration tests against the running Postgres (make up first)
	uv run pytest -m db

check: lint typecheck test ## Everything CI runs

up: ## Start Postgres + MLflow (docker compose)
	docker compose up -d --build --wait

down: ## Stop local services (volumes persist)
	docker compose down

psql: ## Open a psql shell on the app database
	docker compose exec db psql -U f2f -d f2f

data: ## Verify the committed raw data (re-fetch from Kaggle, or DATA_FROM=<dir>, if it's missing)
	uv run f2f data fetch $(if $(DATA_FROM),--from-dir $(DATA_FROM),)

seed: ## Restore the dev database from the committed seed (everything, no training; make up first)
	deploy/seed.sh load

db: ## Migrate the database and load raw + core tables
	uv run f2f db migrate
	uv run f2f db load

docs: ## Serve the docs at http://localhost:8001
	uv run --group docs mkdocs serve -a localhost:8001

docs-build: ## Build the docs site (strict: any warning fails)
	uv run --group docs mkdocs build --strict

figures: ## Regenerate docs/assets/figures from the database (make up db first; light + dark PNGs)
	uv run python scripts/make_figures.py

cli-docs: ## Refresh the captured `f2f --help` output used by the CLI reference page
	uv run python scripts/cli_help.py

ui-install: ## Install frontend deps (npm ci in frontend/)
	cd frontend && npm ci

ui-dev: ## Vite dev server (proxies /api to VITE_API_TARGET, default http://localhost:8090)
	cd frontend && npm run dev

ui-build: ## Build the dashboard into frontend/dist (served by FastAPI)
	cd frontend && npm run build

ui-check: ## Frontend typecheck + lint + unit tests
	cd frontend && npm run check

serve: up ## Run everything: services, dashboard build, API + agent (default http://localhost:8090)
	@test -d frontend/node_modules || $(MAKE) ui-install
	@$(MAKE) ui-build
	@echo "Dashboard: http://localhost:$(PORT)   (agent model: $(LLM_PROVIDER)/$(LLM_MODEL))"
	F2F_LLM_PROVIDER=$(LLM_PROVIDER) F2F_LLM_MODEL=$(LLM_MODEL) \
		uv run uvicorn forecast_to_floor.api.server:app --port $(PORT)
