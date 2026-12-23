"""Loader for actual PetFinder.my starter data used by the demo seed.

The repository ships a small attributed subset of the public Kaggle
"petfinder-mini.csv" table in ``backend/data/petfinder_sample.csv``. To extract
a different subset from a local copy of the starter dataset:

    PETFINDER_CSV=/path/to/petfinder-mini.csv python scripts/petfinder.py \
        --extract --indices 0,41,136,97

No network requests are made and petfinder.my is never scraped. Descriptions are
sanitised (emails, URLs, phone/long digit strings removed) before use.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = BACKEND_ROOT / "data" / "petfinder_sample.csv"
DEFAULT_INDICES = [0, 41, 136, 97]

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+?60|0)1?\d[\d\s().-]{6,}\d")
LONG_DIGITS_RE = re.compile(r"\b\d{7,}\b")
SPACES_RE = re.compile(r"\s+")

DEMO_NOTE = (
    "Demo profile from the public PetFinder.my Kaggle starter dataset; "
    "the vet bill, clinic and payments in this campaign are synthetic."
)


def sanitize_text(text: str) -> str:
    """Remove contact details and normalise whitespace, keeping the real story."""
    cleaned = EMAIL_RE.sub("[redacted]", text or "")
    cleaned = URL_RE.sub("[redacted]", cleaned)
    cleaned = PHONE_RE.sub("[redacted]", cleaned)
    cleaned = LONG_DIGITS_RE.sub("[redacted]", cleaned)
    # Tidy common contact prompts that could invite off-platform messages.
    cleaned = re.sub(
        r"\b(please\s+)?(call|sms|whatsapp|contact)\s+(me\b|us\b)?[^.!?\n]*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return SPACES_RE.sub(" ", cleaned).strip()


def _format_age(months_raw: str) -> str:
    try:
        months = int(float(months_raw))
    except (TypeError, ValueError):
        return "Unknown age"
    if months < 12:
        return f"{months} month{'s' if months != 1 else ''}"
    years, rem = divmod(months, 12)
    base = f"{years} year{'s' if years != 1 else ''}"
    return f"{base} {rem} month{'s' if rem != 1 else ''}" if rem else base


def _pet_name(row: dict, fallback: str) -> str:
    text = (row.get("Description") or "").strip()
    match = re.match(r"^(?:This is\s+)?([A-Z][a-zA-Z]{2,14})\b", text)
    if match:
        name = match.group(1)
        if name.lower() not in {
            "the", "this", "she", "he", "they", "we", "my", "found", "rescued",
            "looking", "need", "please", "adoption", "adopt", "stray", "female",
            "male", "good", "very", "just", "hello", "currently", "read", "full",
            "cross", "adopted",
        }:
            return name
    return fallback


def read_rows(csv_path: Path | None = None) -> list[dict]:
    path = csv_path or Path(os.environ.get("PETFINDER_CSV", SAMPLE_CSV))
    if not path.exists():
        raise FileNotFoundError(
            f"PetFinder starter CSV not found at {path}. "
            "Set PETFINDER_CSV or keep backend/data/petfinder_sample.csv."
        )
    with path.open(newline="", encoding="utf-8", errors="replace") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


def load_seed_records(csv_path: Path | None = None, limit: int | None = None) -> list[dict]:
    """Return cleaned, actual PetFinder starter records for demo campaigns."""
    records: list[dict] = []
    for idx, row in enumerate(read_rows(csv_path)):
        description = sanitize_text(row.get("Description", ""))
        if len(description) < 40:
            continue
        fallback = f"Pet{idx + 1}"
        name = _pet_name(row, fallback)
        records.append(
            {
                "source_row": idx,
                "pet_name": name,
                "species": row.get("Type", "Pet").strip() or "Pet",
                "breed": row.get("Breed1", "").strip(),
                "gender": row.get("Gender", "").strip(),
                "age_months": row.get("Age", ""),
                "pet_age": _format_age(row.get("Age", "")),
                "color": ", ".join(
                    c for c in (row.get("Color1", ""), row.get("Color2", ""))
                    if c and c.strip() and c.strip().lower() != "no color"
                ),
                "health": row.get("Health", "").strip(),
                "vaccinated": row.get("Vaccinated", "").strip(),
                "sterilized": row.get("Sterilized", "").strip(),
                "fee_rm": row.get("Fee", "0").strip() or "0",
                "description": description,
                "story": f"{description}\n\n({DEMO_NOTE})",
                "source": "PetFinder.my Kaggle starter sample (petfinder-mini.csv)",
            }
        )
        if limit and len(records) >= limit:
            break
    return records


def extract_sample(source_csv: Path, output_csv: Path, indices: list[int]) -> int:
    with source_csv.open(newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = list(reader)
    chosen = [rows[i] for i in indices if 0 <= i < len(rows)]
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(chosen)
    return len(chosen)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect/extract PetFinder starter data")
    parser.add_argument("--extract", action="store_true", help="Extract rows from --source")
    parser.add_argument("--source", type=Path, default=None, help="Path to petfinder-mini.csv")
    parser.add_argument("--output", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--indices", default=",".join(str(i) for i in DEFAULT_INDICES))
    parser.add_argument("--show", action="store_true", help="Print cleaned seed records")
    args = parser.parse_args()
    if args.extract:
        source = args.source or Path(os.environ["PETFINDER_CSV"])
        indices = [int(x) for x in args.indices.split(",") if x.strip()]
        count = extract_sample(source, args.output, indices)
        print(f"Wrote {count} rows from {source} to {args.output}")
        return 0
    records = load_seed_records()
    if args.show:
        for r in records:
            print(f"{r['pet_name']} ({r['species']}, {r['breed']}, {r['pet_age']}): {r['description'][:90]}...")
    else:
        print(f"{len(records)} PetFinder starter records available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
