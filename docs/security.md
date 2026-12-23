# Security notes

PawProof handles sensitive documents (vet bills can contain names, phone numbers and
addresses). This document lists the implemented controls and the known limitations of the
demo deployment.

## Implemented controls

| Area | Control |
|---|---|
| Authentication | Passwords hashed with bcrypt (cost 12; 4 in tests); signed, HTTP-only, SameSite=Lax session cookie with expiry; generic login errors. |
| Authorization | Role checks (`rescuer`, `reviewer`, `admin`) on every protected route; ownership checks on campaign, uploads, files, updates; non-owners get 404 for private campaign/file access. |
| CSRF | Double-submit cookie: `/api/auth/csrf` sets a cookie and returns a token; every mutating `/api` request must send matching `X-CSRF-Token`. Verified in middleware with constant-time compare. |
| Upload validation | Size cap (8 MB), JPEG/PNG/WebP only, animated images rejected, Pillow `verify()` + full decode; non-images rejected with 422. |
| Image sanitisation | Every upload is re-encoded to a fresh JPEG; EXIF, ICC, XMP and comments are not copied. Hidden payloads and metadata are dropped. |
| Bill redaction | Personal-data patterns and labels are detected on OCR line boxes and irreversibly pixelated/blurred on the displayed derivative. Safe fallbacks blur the header area or whole image if redaction/OCR fails. Originals are never served via the API. |
| Private storage | Files live under `MEDIA_ROOT` with random keys; path traversal is rejected; access only through authenticated endpoints (owner or reviewer/admin) or approved-public endpoints. Responses use `Cache-Control: private, no-store` (public approved images: short public cache) and `X-Content-Type-Options: nosniff`. |
| Rate limiting | Per-IP sliding window, stricter on login/register than general API; returns 429 with `Retry-After`. Disabled only in tests via env. |
| Secrets | All secrets/config come from environment variables (`SECRET_KEY`, `DATABASE_URL`, etc.); `.env` and venvs are git-ignored; `.env.example` contains placeholders only. |
| Review integrity | Immutable-style `ReviewAction` + `AuditLog` rows record actor, action, reason and timestamp. Integrity checks only flag; reviewers decide. |
| Payments | Sandbox only. No payment provider keys, no card/bank fields, no real transfers; responses and UI carry explicit sandbox labels. |
| Headers / errors | `X-Content-Type-Options: nosniff`, `Referrer-Policy`, requested `X-Request-ID`; unhandled errors return generic 500 and are logged server-side. |
| Demo data | Bills, accounts, clinics, payments, evaluation images and placeholder photos are generated/synthetic. Seeded pet profiles use four attributed rows of the public PetFinder.my Kaggle starter dataset loaded via `scripts/petfinder.py`, which strips email/URL/phone patterns; no live scraping or API calls are made. |

## Threat model highlights

- **Malicious upload / stored XSS via images:** mitigated by allow-listing raster formats,
  rejecting SVG/HTML/animated content, full decode + re-encode, serving as JPEG with
  `nosniff`, and never rendering uploaded filenames as HTML.
- **PII leakage from vet bills:** reduced by redaction before storage/display, private
  originals, authenticated file routes and public access limited to approved campaigns.
  Redaction is heuristic (OCR + patterns), so a reviewer should still inspect bills and a
  missed field should be reported; the safe fallback blurs the header or whole bill.
- **Campaign spam / abuse:** rate limits, human review queue and approval requirement
  before public visibility.
- **Reviewer mistakes / fraud:** automatic flags surface mismatched totals, reused images
  and editing traces; audit log keeps decisions attributable.

## Known limitations (be honest)

- **Rate limiter is in-process** (single worker). Multi-worker/serverless production must
  move to a shared store such as Redis.
- **Cookie `Secure` flag** defaults to false for local HTTP; set `COOKIE_SECURE=true` and
  serve over HTTPS in any real deployment.
- **No email verification/password reset/2FA** — out of scope for the competition demo.
  Admin accounts are seeded and roles are assigned by admins.
- **CSRF token is kept in a readable cookie** by design (double-submit) and cached in
  memory by the SPA; it is not a secret from the user, only from cross-site attackers.
- **Local media storage** is not encrypted at rest by the app; rely on disk/volume
  encryption and backups in production. Storage abstraction is ready for S3/MinIO.
- **Redaction is not perfect** — OCR misses or unusual layouts can leak PII; review the
  redacted image and tune patterns/labels. Originals are retained privately; define a
  retention/deletion policy before real use.
- **Tamper model is weak** on synthetic pixel-only edits (see `docs/ml-evaluation.md`);
  it is auxiliary only and never auto-rejects. EXIF-presence signals can be stripped by
  knowledgeable bad actors.
- **Dependency and container scanning** (e.g. Dependabot, Trivy) and security headers like
  a full CSP are not yet configured. Add those before public production use.
- **DB schema** uses `create_all` for the demo; adopt migrations (Alembic) before schema
  evolution in production.
