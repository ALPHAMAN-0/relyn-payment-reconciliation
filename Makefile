# One command per job. `make` on its own lists them.
.DEFAULT_GOAL := help
.PHONY: help run report local test test-all lint reset

help: ## list the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

run: ## everything: PostgreSQL, the reconcile job, then the API on http://127.0.0.1:8000
	docker compose up --build

report: ## reconcile once through PostgreSQL; rewrites REPORT.md and report.json
	docker compose run --rm --build reconcile

local: ## the same report without Docker or a database (needs uv)
	uv run recon run --no-db --data data --out .

test: ## fast tests, no database needed (needs uv)
	uv run pytest -m "not db"

test-all: ## every test, the PostgreSQL ones included, inside Docker
	docker compose --profile test run --rm --build tests

lint: ## ruff and mypy (needs uv)
	uv run ruff check src tests
	uv run ruff format --check src tests
	uv run mypy

reset: ## stop everything and delete the database volume
	docker compose --profile test down --volumes --remove-orphans
