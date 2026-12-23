from scripts.petfinder import load_seed_records, sanitize_text


def test_sanitize_text_removes_contact_details():
    raw = (
        "Nibble is playful. Call or WhatsApp me at 012-345 6789 or email "
        "rescuer@example.com. See https://example.com/nibble for photos."
    )
    cleaned = sanitize_text(raw)
    assert "012-345 6789" not in cleaned
    assert "rescuer@example.com" not in cleaned
    assert "example.com" not in cleaned
    assert "Nibble is playful." in cleaned


def test_seed_records_come_from_attributed_starter_sample():
    records = load_seed_records()
    assert len(records) == 4
    names = [r["pet_name"] for r in records]
    assert names == ["Nibble", "Skippy", "Baobob", "Mocha"]
    assert records[0]["species"] == "Cat"
    assert records[0]["breed"] == "Tabby"
    assert records[1]["species"] == "Dog"
    assert records[3]["breed"] == "Siamese"
    for record in records:
        assert len(record["description"]) >= 40
        assert "PetFinder.my Kaggle starter" in record["source"]
        assert "Demo profile from the public PetFinder.my Kaggle starter dataset" in record["story"]
