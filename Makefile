.PHONY: help setup install lint format test db-up db-down db-check download-data inspect-data profile-data llm-check embedding-info embedding-check normalize-data load-subset db-counts embed-documents embed-demo-vehicle demo-vehicle-embedding embedding-counts retrieve balanced-retrieval answer balanced-answer eval eval-retrieval eval-answer demo api frontend-install frontend-dev frontend-build

PYTHON ?= python3

help:
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "%-18s %s\n", $$1, $$2}'

setup: install ## Install the local development environment.

install: ## Install the package with development dependencies.
	$(PYTHON) -m pip install -e ".[dev]"

lint: ## Run Ruff lint checks.
	$(PYTHON) -m ruff check .

format: ## Format code with Ruff.
	$(PYTHON) -m ruff format .

test: ## Run the test suite.
	$(PYTHON) -m pytest

db-up: ## Start local Postgres with pgvector.
	docker compose up -d postgres

db-down: ## Stop local Postgres.
	docker compose down

db-check: ## Check configured Postgres and pgvector readiness.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli db-check

download-data: ## Download official public NHTSA source data.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli download-data

inspect-data: ## Inspect local raw data files.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli inspect-data

profile-data: ## Profile downloaded raw NHTSA files and write a JSON artifact.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli profile-data

llm-check: ## Check LM Studio local API readiness.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli llm-check

embedding-info: ## Print local embedding configuration without loading by default.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli embedding-info

embedding-check: ## Check local LM Studio embedding endpoint and vector dimension.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli embedding-check

normalize-data: ## Normalize the default local NHTSA subset into JSONL artifacts.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli normalize-data

load-subset: ## Load normalized subset artifacts into local Postgres.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli load-subset

db-counts: ## Count normalized source tables and unified RAG documents.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli db-counts

embed-documents: ## Embed a safe default batch of RAG documents.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli embed-documents

embed-demo-vehicle: ## Embed all 2021 Ford Bronco Sport RAG documents.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli embed-demo-vehicle

demo-vehicle-embedding: embed-demo-vehicle ## Alias for the demo vehicle embedding run.

embedding-counts: ## Count embedding coverage by model, vehicle, and source type.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli embedding-counts

retrieve: ## Retrieve evidence for the default Bronco Sport sample query.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli retrieve --make FORD --model "BRONCO SPORT" --model-year 2021 --query "engine stalling and loss of power" --top-k 10

balanced-retrieval: ## Retrieve the demo query with source-aware budgets.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli retrieve --make FORD --model "BRONCO SPORT" --model-year 2021 --query "engine stalling and loss of power" --top-k 9

answer: ## Generate an evidence-backed answer for the default Bronco Sport sample query.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli answer --make FORD --model "BRONCO SPORT" --model-year 2021 --query "engine stalling and loss of power" --top-k 8

balanced-answer: ## Answer the demo query with source-aware retrieval evidence.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli answer --make FORD --model "BRONCO SPORT" --model-year 2021 --query "engine stalling and loss of power" --top-k 9

eval: ## Run the default retrieval source-coverage eval.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli eval

eval-retrieval: ## Run the retrieval source-coverage eval pack.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli eval-retrieval --top-k 9

eval-answer: ## Run deterministic checks against a generated balanced answer.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli eval-answer --top-k 9

demo: ## Run the full local Bronco Sport demo workflow.
	PYTHONPATH=src $(PYTHON) -m garagelens.cli demo

api: ## Run the local FastAPI backend for the portfolio UI.
	PYTHONPATH=src $(PYTHON) -m garagelens.api

frontend-install: ## Install frontend dependencies.
	npm --prefix frontend install

frontend-dev: ## Run the local Vite frontend.
	npm --prefix frontend run dev

frontend-build: ## Build the local Vite frontend.
	npm --prefix frontend run build
