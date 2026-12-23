# PetFinder starter sample

`petfinder_sample.csv` is a tiny, unmodified subset (rows 0, 41, 136, 97 + header)
of the public **PetFinder.my Adoption Prediction** starter table
(`petfinder-mini.csv`) provided for the Kaggle competition
"PetFinder.my - AI Fur Good". It is used by `backend/scripts/petfinder.py` and
`backend/scripts/seed.py` to give demo campaigns realistic pet profiles and
descriptions.

- Source: Kaggle competition starter data, `petfinder-mini.csv` (local copy).
- No live PetFinder.my website/API was scraped or called.
- Original data ownership and Kaggle/competition terms remain with PetFinder.my
  and the dataset owners; this small attributed sample is included for
  reproducible demos. See the top-level `NOTICE` file.
- Personal contact details (phone numbers, emails, URLs, long digit strings) are
  stripped by `petfinder.py` before the data is used in the app. Descriptions are
  public adoption listings and are shown as demo story content.
- Vet bills, clinic names, rescuer accounts, payments and pet photos remain
  synthetic. The dataset contains no vet bills.
