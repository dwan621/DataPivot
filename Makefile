.RECIPEPREFIX = >
SHELL := /bin/bash
ifeq ($(OS),Windows_NT)
PNPM ?= pnpm.cmd
DOCKER ?= docker.exe
else
PNPM ?= pnpm
DOCKER ?= docker
endif
.PHONY: bootstrap lint typecheck test-backend test-frontend test up-infra-lite up-infra-full up-full down down-full api-client smoke-m0 e2e-m0 bench live-e2e-m1 ds-driver minio-image ci demo demo-stop demo-reset

bootstrap:
> cd backend && uv sync --all-extras
> cd frontend && $(PNPM) install

lint:
> cd backend && uv run ruff check app tests
> cd frontend && $(PNPM) lint

typecheck:
> cd backend && uv run mypy app
> cd frontend && $(PNPM) typecheck

test-backend:
> cd backend && uv run pytest -q

test-frontend: api-client
> cd frontend && $(PNPM) test --run

test: test-backend test-frontend

minio-image:
> bash scripts/fetch-minio.sh

up-infra-lite: minio-image
> @test -f .env || cp .env.example .env
> $(DOCKER) compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml --env-file .env --env-file infra/versions.env up -d

up-infra-full: minio-image ds-driver
> @test -f .env || cp .env.example .env
> $(DOCKER) compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml -f infra/compose/compose.full.yaml --env-file .env --env-file infra/versions.env up -d

up-full: up-infra-full

down:
> @test -f .env || cp .env.example .env
> $(DOCKER) compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml --env-file .env --env-file infra/versions.env down

down-full:
> @test -f .env || cp .env.example .env
> $(DOCKER) compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml -f infra/compose/compose.full.yaml --env-file .env --env-file infra/versions.env down

api-client:
> bash scripts/gen-api.sh

smoke-m0:
> bash scripts/smoke-m0.sh

e2e-m0:
> cd frontend && $(PNPM) exec playwright test --config=tests/playwright.config.ts tests/e2e/m0.spec.ts

bench:
> cd backend && uv run python ../scripts/benchmark.py

live-e2e-m1:
> cd backend && uv run python ../scripts/live_m1_e2e.py

ds-driver:
> bash scripts/fetch-ds-driver.sh

ci: lint typecheck test

demo:
> bash scripts/demo.sh

demo-reset:
> bash scripts/demo-reset.sh

demo-stop:
> @if [ -f .demo/backend.pid ]; then kill $$(cat .demo/backend.pid) 2>/dev/null || true; rm -f .demo/backend.pid; fi
> @if [ -f .demo/frontend.pid ]; then kill $$(cat .demo/frontend.pid) 2>/dev/null || true; rm -f .demo/frontend.pid; fi
