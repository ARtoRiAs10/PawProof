# PawProof

**Vet-bill fundraising for animal rescuers — with receipts people can trust.**

PawProof is a production-shaped, mobile-first demo built for the Kaggle competition
**"PetFinder.my - AI Fur Good"**. Rescuers upload a vet bill and pet photos; OCR reads the
bill, automatic checks flag possible problems, a human reviewer approves or rejects the
campaign with a full audit trail, and approved campaigns get a public page with a cost
breakdown, progress, share button, donor updates and **sandbox-only** payments.

> **Demo notice:** every page carries a "Demo" label. All seeded people, pets, clinics,
> images, bills and payments are synthetic and made up. Nothing was scraped from
> petfinder.my or anywhere else. Payments are sandbox records only — no real money moves
> and no payment provider is connected.

![Tests](https://img.shields.io/badge/tests-backend%2024%20%C2%B7%20ML%204%20%C2%B7%20unit%206%20%C2%B7%20e2e%204-brightgreen)
![Stack](https://img.shields.io/badge/stack-Next.js%20%2B%20FastAPI%20%2B%20PostgreSQL%20%2B%20Docker-blue)

## Screenshots

Playwright captures the five key screens at mobile (390px) and desktop (1440px) using
seeded demo data only. Files live in [`/screenshots`](./screenshots):

| Screen | Mobile | Desktop |
|---|---|---|
| Home | [home-mobile.png](./screenshots/home-mobile.png) | [home-desktop.png](./screenshots/home-desktop.png) |
| Campaign form | [campaign-form-mobile.png](./screenshots/campaign-form-mobile.png) | [campaign-form-desktop.png](./screenshots/campaign-form-desktop.png) |
| Bill review | [bill-review-mobile.png](./screenshots/bill-review-mobile.png) | [bill-review-desktop.png](./screenshots/bill-review-desktop.png) |
| Campaign page | [campaign-page-mobile.png](./screenshots/campaign-page-mobile.png) | [campaign-page-desktop.png](./screenshots/campaign-page-desktop.png) |
| Reviewer queue | [reviewer-queue-mobile.png](./screenshots/reviewer-queue-mobile.png) | [reviewer-queue-desktop.png](./screenshots/reviewer-queue-desktop.png) |

## Features

1. **Accounts and roles** — rescuer sign-up/login; `rescuer`, `reviewer`, `admin` roles;
   self-registration always creates a rescuer, admins assign other roles.
2. **Campaign form** — pet details, story, photos, vet bill, goal in RM; saves as a draft.
3. **OCR + rescuer correction** — Tesseract reads the bill (behind a small OCR interface);
   the rescuer edits line items and total, then confirms.
4. **Integrity checks (flags only, human decides)** — totals that do not add up, goal below
   bill, exact reused images, near-duplicate images (visual-signature correlation), and
   editing signals (EXIF software traces captured before metadata stripping, heuristic
   double-save/ELA checks, and an optional ML score).
5. **Reviewer queue** — approve, reject or ask for more information, with reason and an
   append-only audit log.
6. **Public campaign page** — progress, cost breakdown, redacted bill, share button, donor
   updates, sandbox donation flow.
7. **Sandbox payments** — clearly labelled on every screen and in every response; no real
   provider keys or card data.
8. **Privacy & security** — uploads validated and re-encoded, metadata stripped, personal
   data redacted from bills, private file storage with authenticated access, CSRF
   double-submit protection, per-IP rate limits, secrets from environment variables.
9. **Config-first UI** — copy, labels and demo data in `frontend/src/config/site.ts`;
   colours and spacing in `frontend/src/config/theme.css`; thresholds and limits in
   `backend/app/core/config.py`.
10. **ML module** — standalone `ml/` package with baselines, candidate models, a synthetic
    evaluation script and an honest report in [`docs/ml-evaluation.md`](./docs/ml-evaluation.md).

## Quick start (local)

Requirements: Python 3.12, Node 22, Docker (for PostgreSQL), Tesseract OCR.

```bash
# 1. PostgreSQL
docker compose up -d db

# 2. Backend + ML dependencies
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e . -e ../ml "pytest>=8" "httpx>=0.27" "ruff>=0.6"

# 3. Demo data (drops and recreates tables; synthetic only)
.venv/bin/python scripts/seed.py

# 4. API (terminal A)
.venv/bin/uvicorn app.main:app --reload --port 8000

# 5. Web (terminal B)
cd ../frontend
npm install
npm run dev
```

Open <http://localhost:3000>. The frontend proxies `/api/*` to `API_URL`
(default `http://localhost:8000`), so session cookies are same-origin.

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Rescuer | `rescuer@demo.pawproof.my` | `DemoPass123!` |
| Reviewer | `reviewer@demo.pawproof.my` | `DemoPass123!` |
| Admin | `admin@demo.pawproof.my` | `DemoPass123!` |

The login page also has one-click demo buttons. Seeded campaigns:

- `/campaigns/mochi-the-brave-kitten` — approved, partially funded (cat).
- `/campaigns/coco-hopeful-bunny` — approved, fully funded (rabbit).
- `/campaigns/manage/4/bill-review` — rescuer draft with unconfirmed OCR bill (Luna).
- Reviewer queue — Biscuit, submitted with totals mismatch, reused/near-duplicate images
  and an editing-signal flag.

### Docker Compose (full stack)

```bash
docker compose up --build -d
docker compose exec api python scripts/seed.py
# open http://localhost:3000  (API: http://localhost:8000, docs at /api/docs)
```

Set a real `SECRET_KEY` in the environment for any shared deployment.

## Tests

```bash
# Backend unit + integration (needs PostgreSQL test DB; see TEST_DATABASE_URL)
cd backend && .venv/bin/python -m pytest -q tests

# ML unit tests + evaluation report
cd ml && ../backend/.venv/bin/python -m pytest -q tests && ../backend/.venv/bin/python -m evaluation.run_eval

# Frontend typecheck + unit tests
cd frontend && npm run typecheck && npm run test:unit

# End-to-end + accessibility (axe) tests — servers running and demo data seeded
cd frontend && PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 npx playwright test

# Screenshots into /screenshots
cd frontend && PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 npx playwright test --config=playwright.screenshots.config.ts
```

`make` exposes the same targets (`make test-backend`, `make test-ml`, `make test-frontend`,
`make test-e2e`, `make screenshots`). GitHub Actions runs all of these on every push/PR
with PostgreSQL and Tesseract, and uploads screenshots as artifacts.

Current test coverage in this repo:

- **Backend:** 24 pytest tests covering auth, roles, CSRF, uploads (metadata stripping,
  re-encoding, malicious files), private access, OCR parsing, redaction, integrity flags,
  review workflow, audit log, sandbox payments, public visibility and rate limiter.
- **ML:** 4 tests for hashing, reuse variants, features and deterministic evaluation.
- **Frontend:** 6 Vitest unit tests, 4 Playwright tests (full rescuer → reviewer → donor
  journey, error/empty/role-guard states, and axe WCAG A/AA checks on key pages).

## ML evaluation summary (actual numbers)

From `ml/artifacts/metrics.json` / [`docs/ml-evaluation.md`](./docs/ml-evaluation.md),
evaluated on **synthetic** documents generated by the repo script:

| Task | Baseline | Candidate | Precision | Recall |
|---|---|---|---|---|
| Altered-document detection | EXIF/ELA/blockiness rules: 0.00 / 0.00 | Logistic regression on image/ELA/compression features: **0.5079 / 0.4571** | 0.5079 | 0.4571 |
| Reused / near-duplicate detection | Exact SHA-256 match: 0.00 / 0.00 | Visual-signature correlation ≥ 0.99: **0.9872 / 0.9625** | 0.9872 | 0.9625 |

These are **not** real-world claims: the test set is small and synthetic, and the altered
bills are saved-edited-saved while clean bills follow the same pipeline. The tamper model
performs close to chance on this harder synthetic set, so PawProof does **not** use it as a
verdict or a primary flag — it only records the score alongside heuristics like EXIF
software tags. In production the reuse detector can also false-positive on visually similar
but genuinely different documents (e.g. standardised forms). Re-run the script to
reproduce the numbers; never hand-edit the report.

## Repository layout

```
PawProof/
├── backend/                 FastAPI + SQLAlchemy + PostgreSQL
│   ├── app/
│   │   ├── api/             auth, campaigns, files, review, admin, public
│   │   ├── core/            config, security, deps, rate_limit, logging
│   │   ├── db/              engine + session
│   │   ├── services/        storage, images, ocr, redaction, integrity, audit
│   │   ├── models.py        users, campaigns, images, bills, findings,
│   │   │                    review actions, audit logs, sandbox payments, updates
│   │   ├── schemas.py       Pydantic inputs/outputs
│   │   └── main.py          app wiring, CSRF/rate-limit/logging middleware
│   ├── scripts/             seed.py (synthetic demo data), init_db.py
│   ├── tests/               pytest unit + integration tests
│   └── Dockerfile
├── ml/                      standalone ML module (installed editable by backend)
│   ├── pawproof_ml/         hashing, features, tamper model, synthetic generator
│   ├── evaluation/          dataset, metrics, run_eval.py
│   ├── artifacts/           metrics.json + trained tamper_model.pkl
│   └── tests/
├── frontend/                Next.js (App Router) + TypeScript
│   ├── src/app/             pages (home, auth, dashboard, form, bill review,
│   │                        reviewer queue/detail, public campaign)
│   ├── src/components/      layout, badges, states, findings, share, progress
│   ├── src/config/          site.ts (copy/settings), theme.css (colours/tokens)
│   ├── src/lib/             api client with CSRF, auth context, formatting, types
│   ├── scripts/             Playwright screenshot capture
│   ├── tests/unit/          Vitest
│   ├── tests/e2e/           Playwright flow + axe accessibility
│   └── Dockerfile
├── docs/                    architecture, security, ML evaluation, cost estimate
├── screenshots/             generated 390px + 1440px screenshots
├── .github/workflows/ci.yml
├── docker-compose.yml
├── Makefile
└── .env.example
```

## Configuration

- **UI copy and demo data:** `frontend/src/config/site.ts`.
- **Colours, radii, spacing:** `frontend/src/config/theme.css` (CSS variables).
- **Backend settings:** `backend/app/core/config.py`, overridable with env vars documented
  in `.env.example` (database URL, secret key, media root, thresholds, rate limits,
  allowed origins, demo/sandbox flags).
- **ML thresholds:** `VISUAL_SIMILARITY_THRESHOLD`, `ASPECT_RATIO_TOLERANCE`,
  `PHASH_REUSE_THRESHOLD`, `TOTALS_TOLERANCE_RM`, `TAMPER_MODEL_THRESHOLD`.

## Documentation

- [Architecture](./docs/architecture.md) — components, data flow, roles, upload pipeline.
- [Security](./docs/security.md) — controls, threat model and known limitations.
- [ML evaluation](./docs/ml-evaluation.md) — generated metrics and limitations.
- [Cost estimate per 1,000 users](./docs/cost-estimate.md) — assumptions and monthly ranges.

## Known limitations / honest notes

- Built as a competition demo. Schema creation uses `create_all` (`scripts/init_db.py`);
  add Alembic migrations before evolving a long-lived production database.
- Rate limiting is in-process; use a shared store (e.g. Redis) behind the same interface
  for multi-worker production deployments.
- OCR defaults to Tesseract via `backend/app/services/ocr.py`; swap the implementation
  behind `run_ocr` for a heavier model without changing the API contract.
- Storage is a private local directory (`MEDIA_ROOT`) behind a small abstraction; swap in
  S3/MinIO with signed URLs for scale.
- Payments are **sandbox only** by design for this competition demo. No real payment
  integration exists.
- Screenshots and seed data are synthetic; the demo pet photos are drawn placeholders.
