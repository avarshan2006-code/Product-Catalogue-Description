import pandas as pd

from app import (
    REQUIRED_COLUMNS,
    forbidden_attribute_scan,
    validate_csv,
    validate_generated,
    word_count,
)


def make_row(**overrides):
    row = {
        "product_id": "P001",
        "category": "Shoes",
        "brand": "Apex",
        "material": "Leather",
        "color": "Black",
        "size": "UK 9",
        "price": "2499",
        "features": "Cushioned sole; Lace-up",
    }
    row.update(overrides)
    return pd.Series(row)


def test_required_columns_validated():
    df = pd.DataFrame([make_row().to_dict()])
    errors, _ = validate_csv(df)
    assert not errors


def test_missing_required_column_reported():
    df = pd.DataFrame({"product_id": ["P001"]})
    errors, _ = validate_csv(df)
    assert any("Missing required columns" in error for error in errors)


def test_empty_csv_reported():
    errors, cleaned = validate_csv(pd.DataFrame())
    assert errors
    assert cleaned.empty


def test_missing_attribute_is_flagged():
    row = make_row(material="")
    df = pd.DataFrame([row.to_dict()])
    _, cleaned = validate_csv(df)
    assert "material" in cleaned["_missing_key_attributes"].iloc[0]


def test_description_word_count_uses_pandas_compatible_count():
    text = " ".join(["attribute"] * 60)
    assert word_count(text) == 60


def test_valid_generated_output_passes():
    row = make_row()
    result = {
        "title": "Apex Leather Black Shoes",
        "description": " ".join(
            ["Apex"] * 10 + ["Leather"] * 10 + ["Black"] * 10 +
            ["Cushioned"] * 10 + ["Lace-up"] * 10 + ["Shoes"] * 10
        ),
        "keywords": ["Apex shoes", "black leather shoes", "UK 9 shoes", "cushioned sole", "lace-up shoes"],
    }
    title, description, keywords, suspicious = validate_generated(result, row)
    assert len(title) <= 70
    assert 60 <= word_count(description) <= 90
    assert len(keywords.split("; ")) == 5
    assert not suspicious


def test_title_over_limit_fails():
    row = make_row()
    result = {
        "title": "X" * 71,
        "description": " ".join(["Apex", "Shoes"] * 30),
        "keywords": ["a", "b", "c", "d", "e"],
    }
    try:
        validate_generated(result, row)
        assert False, "Expected title length validation to fail"
    except ValueError as exc:
        assert "70" in str(exc)


def test_description_word_limit_fails():
    row = make_row()
    result = {
        "title": "Apex Shoes",
        "description": "Apex shoes",
        "keywords": ["a", "b", "c", "d", "e"],
    }
    try:
        validate_generated(result, row)
        assert False, "Expected description word validation to fail"
    except ValueError as exc:
        assert "words" in str(exc)


def test_keywords_require_exactly_five():
    row = make_row()
    result = {
        "title": "Apex Shoes",
        "description": " ".join(["Apex", "shoes"] * 30),
        "keywords": ["one", "two", "three", "four"],
    }
    try:
        validate_generated(result, row)
        assert False, "Expected keyword count validation to fail"
    except ValueError as exc:
        assert "exactly 5" in str(exc)


def test_attribute_hallucination_is_scanned():
    row = make_row()
    suspicious = forbidden_attribute_scan(
        "A clinically proven waterproof smart shoe",
        row,
    )
    assert "clinically" in suspicious
    assert "proven" in suspicious
    assert "waterproof" in suspicious


def test_product_with_only_two_attributes_can_be_validated():
    row = make_row(
        material="",
        brand="",
        color="",
        size="",
        features="",
        category="Shoes",
    )
    _, cleaned = validate_csv(pd.DataFrame([row.to_dict()]))
    assert "brand" in cleaned["_missing_key_attributes"].iloc[0]
    assert "features" in cleaned["_missing_key_attributes"].iloc[0]


def test_very_long_brand_does_not_bypass_title_limit():
    row = make_row(brand="A" * 80)
    result = {
        "title": "A"*71,
        "description": " ".join(["A"*80, "Shoes"] * 30),
        "keywords": ["a", "b", "c", "d", "e"],
    }
    try:
        validate_generated(result, row)
        assert False, "Expected title length validation to fail"
    except ValueError as exc:
        assert "70" in str(exc)
