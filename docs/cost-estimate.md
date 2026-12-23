# Cost estimate per 1,000 users

This is a **planning estimate**, not a measured bill. Prices vary by region, provider and
usage; check current provider pricing before committing. Figures are monthly USD for a
small single-region deployment.

## Assumptions (1,000 monthly active users)

- 1,000 registered users per month; ~150 new campaigns; ~4 images per campaign (600
  uploads) plus ~150 bill uploads; average stored derivative ~250 KB → roughly 0.2–1 GB
  new media per month (retain originals + redacted copies + backups).
- ~50,000 public page views/month; peak ~10 requests/second.
- OCR: Tesseract on CPU, ~3 seconds per bill → ~450 OCR runs/month (uploads + retries)
  is negligible CPU; 1–2 small API instances suffice.
- One managed PostgreSQL instance (small tier) with daily backups.
- Object storage (or a small attached volume) for private media.
- Human review happens on the existing team's time; **reviewer labour is excluded** from
  infrastructure cost.
- Sandbox payments only: no payment processing fees. Real payments would add provider
  fees (~2–3% + fixed fee per transaction) and compliance work.

## Estimated monthly infrastructure (USD)

| Component | Low | High | Notes |
|---|---:|---:|---|
| Web hosting (Next.js) | $0–10 | $20–40 | Hobby/free tier → small managed container/CDN |
| API hosting (FastAPI, 1–2 instances) | $10 | $35 | Includes OCR CPU headroom |
| PostgreSQL (managed, small) | $15 | $45 | Backups included in most tiers |
| Private media storage + backup | $2 | $12 | ~1–10 GB; egress small |
| Monitoring / logging | $0 | $15 | Free tiers → basic paid plan |
| Domain / TLS / email (optional) | $0 | $10 | TLS free with most hosts |
| **Total** | **~$27** | **~$157** | Excludes engineering/review time and real payment fees |

**Per-user equivalent:** roughly **$0.03–$0.16 per monthly active user** at 1,000 users.
The range is wide mainly because free/hobby tiers cover the low end, while managed
databases and containers dominate the high end.

## What would change the estimate

- **Real payments:** add payment processor fees and compliance/PCI-scope work; not part of
  this sandbox demo.
- **Heavier OCR/ML model:** GPU or hosted inference would add $50–$300+/month depending on
  volume; the current Tesseract baseline runs on CPU.
- **Growth to 10,000 users:** fixed costs amortise better, but DB, storage, egress and
  worker capacity scale roughly linearly; re-estimate with real usage metrics.
- **Human review capacity:** the queue is designed for volunteers/staff; labour is usually
  the largest real-world cost, not hosting.

## Cost-control suggestions

- Keep images bounded (resize to ≤2000px, JPEG quality 92) as implemented.
- Use object storage lifecycle rules to expire rejected-campaign originals after a
  defined retention window.
- Cache public campaign pages/CDN for approved content (images already send short public
  cache headers).
- Use free tiers for the demo; enable budget alerts before any public launch.
