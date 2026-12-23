.PHONY: help install dev-db seed backend-dev frontend-dev test-backend test-ml test-frontend test-e2e eval screenshots export-static-demo build-static showcase up down

help:
	@echo "PawProof targets:"
	@echo "  make install        Install backend, ML and frontend dependencies"
	@echo "  make dev-db         Start PostgreSQL with Docker Compose"
	@echo "  make seed           Reset and seed synthetic demo data"
	@echo "  make backend-dev    Run FastAPI on :8000"
	@echo "  make frontend-dev   Run Next.js on :3000"
	@echo "  make test-backend   Run backend unit/integration tests"
	@echo "  make test-ml        Run ML tests and regenerate evaluation report"
	@echo "  make test-frontend  Run frontend unit tests + typecheck"
	@echo "  make test-e2e       Run Playwright end-to-end and accessibility tests"
	@echo "  make eval           Regenerate docs/ml-evaluation.md from synthetic data"
	@echo "  make screenshots    Capture /screenshots at 390px and 1440px"
	@echo "  make export-static-demo  Export seeded demo data for the GitHub Pages build"
	@echo "  make build-static   Build the static showcase into frontend/out"
	@echo "  make showcase       Capture Reddit/showcase screenshots from live GitHub Pages"
	@echo "  make up / down      Start/stop the full Docker Compose stack"

install:
	cd backend && uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -e . -e ../ml "pytest>=8" "httpx>=0.27" "ruff>=0.6"
	cd frontend && npm install

dev-db:
	docker compose up -d db

seed:
	cd backend && .venv/bin/python scripts/seed.py

backend-dev:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend-dev:
	cd frontend && npm run dev

test-backend:
	cd backend && .venv/bin/python -m pytest -q tests

test-ml:
	cd ml && ../backend/.venv/bin/python -m pytest -q tests
	$(MAKE) eval

test-frontend:
	cd frontend && npm run typecheck && npm run test:unit

test-e2e:
	cd frontend && npx playwright test

eval:
	cd ml && ../backend/.venv/bin/python -m evaluation.run_eval

screenshots:
	cd frontend && npx playwright test --config=playwright.screenshots.config.ts

export-static-demo:
	cd backend && .venv/bin/python scripts/export_static_demo.py

build-static:
	cd frontend && npm run build:static

showcase:
	cd frontend && npx playwright test --config=playwright.showcase.config.ts
	backend/.venv/bin/python backend/scripts/make_showcase.py

up:
	docker compose up --build -d
	@echo "Run 'docker compose exec api python scripts/seed.py' to load demo data."
	@echo "Open http://localhost:3000 (sandbox demo)."

down:
	docker compose down
