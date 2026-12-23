# Reddit showcase post — draft

Use the composite images in `/screenshots` (or the individual `showcase-*.png` captures)
and the live link below. Keep the "demo / sandbox / synthetic bills" disclosure visible —
Reddit feedback is much more useful when people know exactly what is real.

**Live demo (GitHub Pages, static browser demo):**
https://artorias10.github.io/PawProof/

**Source code (Apache-2.0):**
https://github.com/ARtoRiAs10/PawProof

**Best images to attach (pick 1–2):**
- `screenshots/reddit-showcase-desktop.png` — 2×2 overview: home, public campaign page,
  bill review, reviewer queue.
- `screenshots/reddit-showcase-mobile.png` — four 390px mobile screens side by side.
- `screenshots/showcase-reviewer-detail-desktop.png` — reviewer view with flagged checks,
  redacted bill and decision audit trail (optional third image / comment).

---

## Title options

1. I built PawProof, a vet-bill fundraising demo with OCR + human review — would you trust this flow? Looking for UX/trust feedback
2. Would you donate through a page like this? Vet-bill fundraising demo (human-reviewed bills, redacted documents, sandbox payments)
3. Feedback wanted: mobile-first vet-bill fundraising demo for animal rescuers (PawProof)

## Post body

Hi everyone,

I'm building **PawProof**, a vet-bill fundraising site for animal rescuers, as a demo for
the Kaggle competition **"PetFinder.my - AI Fur Good"**. I'd love honest feedback on
whether this flow feels trustworthy and clear enough for real donors and rescuers.

**Live demo (static GitHub Pages showcase):**
https://artorias10.github.io/PawProof/

GitHub Pages can't run a backend, so the demo runs a browser-only simulated API on the
same seeded data: demo logins, bill review, reviewer decisions and sandbox donations work
without a server and reset if you clear site data. The full stack is Next.js + FastAPI +
PostgreSQL + Docker (source in the repo).

### What it does

1. **Rescuer** signs up, adds pet details, photos, story, goal in RM and a vet-bill photo.
2. **OCR** reads the bill; the rescuer corrects line items and confirms the total.
3. **Automatic checks flag, never decide:** mismatched totals, reused/near-duplicate
   images, editing traces. They only create flags for a human reviewer.
4. **Reviewer queue:** approve, reject or ask for more information, with a reason and an
   append-only audit log.
5. **Public campaign page:** cost breakdown, progress bar, redacted bill, share button,
   donor updates, and clearly labelled **sandbox-only** donations (no real money).

### What is real vs demo

- **Demo / sandbox:** no real money moves; payments are simulated and labelled
  "SANDBOX PAYMENT".
- **Bills, clinics, rescuer accounts, pet drawings and payments are synthetic.**
- Seeded pet profiles/stories use 4 attributed rows from the public **PetFinder.my Kaggle
  starter dataset** (`petfinder-mini.csv`); nothing was scraped from the live site.
- Code is Apache-2.0. Bill personal details are redacted and uploads are re-encoded with
  metadata stripped in the full-stack version.

### Where I'd really value your feedback

1. **Trust:** looking at the public campaign page, what would make you hesitate to
   donate? What is missing (receipts, vet verification, updates, refunds policy)?
2. **Clarity:** is the cost breakdown + redacted bill + "checks only flag, a human decides"
   explanation easy to understand in 10 seconds?
3. **Rescuer flow:** is "upload bill → correct OCR → confirm → submit" too many steps?
   What would you cut or change?
4. **Reviewer queue:** are the risk flags and decision options (approve / ask for info /
   reject) useful? Anything you'd want in the audit trail?
5. **Design/a11y:** anything broken on your phone, hard to read, or confusing?
6. **Concept fit:** for a pet-welfare fundraising product, what would you build next —
   donor updates, vet-clinic verification, recurring donors, or something else?

I'm especially interested in critique from rescuers/volunteers, donors, and people who
have run crowdfunding campaigns before. Rough feedback is welcome — I'd rather hear it now
than after building more features.

Thanks for looking!

Demo accounts (also one-click on the login page):
- Rescuer: `rescuer@demo.pawproof.my` / `DemoPass123!`
- Reviewer: `reviewer@demo.pawproof.my` / `DemoPass123!`

### Alt text for images

- **Desktop composite:** "PawProof demo screens: home hero, public campaign page for a
  cat named Nibble with progress and sandbox donation box, bill review with redacted vet
  bill and editable OCR line items, and a reviewer queue showing a flagged submission."
- **Mobile composite:** "Four mobile screens of PawProof: home, campaign page, bill
  review, and reviewer queue."

---

## Posting notes

- **Good subreddits to consider:** r/SideProject, r/SideProjectSaturday-type weekly
  threads, r/webdev (use Showoff Saturday / feedback threads where required),
  r/UXDesign or r/design_critiques for design critique, and a Malaysia-focused community
  if local rescue context is relevant. **Check each subreddit's self-promotion rules
  first** and use weekly feedback/showoff threads where required.
- Lead with the live link + a single composite image; put extra screenshots and technical
  details in comments so the post stays easy to scan.
- Reply to feedback with concrete changes; link back to the repo/ML evaluation if someone
  asks how the OCR/integrity checks work.
- Keep the mock-data/sandbox disclosure; never imply the demo campaigns are real pets
  needing real money.
