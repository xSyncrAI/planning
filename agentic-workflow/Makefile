POETRY ?= poetry
PYTHON ?= python3.13
HOST ?= 127.0.0.1
PORT ?= 8001

.DEFAULT_GOAL := help
.PHONY: help install build start dev test lint format check worker

help:
	@echo "make install  Install dependencies using Python 3.13"
	@echo "make start    Start FastAPI with auto-reload on localhost:8001"
	@echo "make worker   Run one demo request from JSON stdin"
	@echo "make test     Run tests"
	@echo "make check    Check formatting, lint, and tests"

install:
	$(POETRY) env use $(PYTHON)
	$(POETRY) install

build: install

start: dev

dev:
	$(POETRY) run uvicorn application:application --reload --host $(HOST) --port $(PORT)

test:
	$(POETRY) run pytest

lint:
	$(POETRY) run ruff check .

format:
	$(POETRY) run ruff format .

check:
	$(POETRY) run ruff format --check .
	$(POETRY) run ruff check .
	$(POETRY) run pytest
	$(POETRY) run python -m src.contracts.check

worker:
	@$(POETRY) run python -m src.worker

# Explicit opt-in database tooling. DB_CONFIG is a private target profile path.
.PHONY: db-upgrade db-current db-check
DB_CONFIG ?=

db-upgrade:
	@test -n "$(DB_CONFIG)" || (echo "DB_CONFIG is required"; exit 1)
	cd .. && "$(CURDIR)/.venv/bin/python" -m database.manage upgrade --config "$(abspath $(DB_CONFIG))" --history workflow

db-current:
	@test -n "$(DB_CONFIG)" || (echo "DB_CONFIG is required"; exit 1)
	cd .. && "$(CURDIR)/.venv/bin/python" -m database.manage current --config "$(abspath $(DB_CONFIG))" --history workflow

db-check:
	cd .. && "$(CURDIR)/.venv/bin/python" -m database.verify
