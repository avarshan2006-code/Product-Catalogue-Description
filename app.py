import json
import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

try:
    from groq import Groq
except ImportError:
    Groq = None


REQUIRED_COLUMNS = [
    "product_id",
    "category",
    "brand",
    "material",
    "color",
    "size",
    "price",
    "features",
]

MISSING_FOCUS_COLUMNS = [
    "product_id",
    "category",
    "brand",
    "material",
    "color",
    "size",
    "features",
]

load_dotenv()


def get_groq_api_key() -> Optional[str]:
    try:
        key = st.secrets["GROQ_API_KEY"]
    except Exception:
        key = os.getenv("GROQ_API_KEY")
    return key if key else None


def get_groq_model() -> str:
    try:
        model = st.secrets["GROQ_MODEL"]
    except Exception:
        model = os.getenv("GROQ_MODEL")
    return model or "openai/gpt-oss-20b"


def normalize_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", normalize_text(text)))


def validate_csv(df: pd.DataFrame) -> tuple[List[str], pd.DataFrame]:
    errors: List[str] = []
    if df is None or df.empty:
        return ["The CSV is empty."], pd.DataFrame()

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing_columns:
        errors.append("Missing required columns: " + ", ".join(missing_columns))

    if missing_columns:
        return errors, df

    cleaned = df.copy()
    for column in REQUIRED_COLUMNS:
        cleaned[column] = cleaned[column].fillna("").map(normalize_text)

    cleaned["_missing_key_attributes"] = cleaned[MISSING_FOCUS_COLUMNS].apply(
        lambda row: ", ".join(column for column in MISSING_FOCUS_COLUMNS if not row[column]),
        axis=1,
    )
    cleaned["_missing_key_attributes"] = cleaned["_missing_key_attributes"].replace("", "None")
    return errors, cleaned


def allowed_attribute_tokens(row: pd.Series) -> set[str]:
    tokens: set[str] = set()
    for column in REQUIRED_COLUMNS:
        value = normalize_text(row[column]).lower()
        if not value:
            continue
        tokens.update(re.findall(r"[a-z0-9]+", value))

    for feature in re.split(r"[;,]", normalize_text(row["features"]).lower()):
        tokens.update(re.findall(r"[a-z0-9]+", feature))
    return tokens


def forbidden_attribute_scan(text: str, row: pd.Series) -> List[str]:
    """
    Heuristic attribute-leak scan for the generated text.
    It flags unknown attribute vocabulary while allowing ordinary writing words.
    """
    text_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    allowed = allowed_attribute_tokens(row)
    universal_words = {
        "a", "an", "and", "at", "for", "from", "in", "of", "on", "or", "the", "to",
        "with", "is", "this", "that", "it", "its", "your", "you", "designed",
        "design", "style", "styled", "look", "feel", "everyday", "product",
        "collection", "choose", "option", "offers", "offering", "feature", "features",
        "made", "modern", "use", "suitable", "quality", "comfortable", "easy",
        "finish", "piece", "daily", "perfect", "enjoy", "experience", "ideal",
    }
    suspicious = sorted(token for token in text_tokens - allowed - universal_words if len(token) > 3)
    return suspicious


def extract_json_object(raw: str) -> Dict[str, object]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            raise ValueError("Groq returned text instead of a valid JSON object.")
        parsed = json.loads(match.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("Groq returned invalid JSON output.")
    return parsed


def build_prompt(row: pd.Series, tone: str) -> tuple[str, str]:
    attribute_fields = [
        "product_id",
        "category",
        "brand",
        "material",
        "color",
        "size",
        "price",
        "features",
    ]
    payload = {field: normalize_text(row[field]) for field in attribute_fields if normalize_text(row[field])}
    system = (
        "You are a careful ecommerce catalogue writer. "
        "Use only attributes supplied in the JSON payload. "
        "Do not invent benefits, certifications, warranties, origin, popularity, or other facts. "
        "Do not use unverifiable comparative or medical claims."
    )
    tone_instruction = (
        "Use a polished, refined Premium tone."
        if tone == "Premium"
        else "Use a warm, clear, approachable Friendly tone."
    )
    user = (
        "Create catalogue copy from this product JSON:\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n\n"
        f"{tone_instruction}\n"
        "Return one valid JSON object with exactly these keys: "
        '"title", "description", "keywords".\n'
        "The title must be at most 70 characters.\n"
        "The description must contain 60 to 90 words.\n"
        "keywords must be an array containing exactly 5 search keywords.\n"
        "The description may mention only attributes that are present in the supplied JSON."
    )
    return system, user


def call_groq(row: pd.Series, tone: str, api_key: str, model: str) -> Dict[str, object]:
    if Groq is None:
        raise RuntimeError("The Groq Python package is not installed.")
    client = Groq(api_key=api_key)
    system, user = build_prompt(row, tone)

    for attempt in range(4):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content
            if not raw or not raw.strip():
                raise ValueError("Groq returned an empty response.")
            time.sleep(2.1)
            return extract_json_object(raw)
        except Exception as exc:
            if "429" in str(exc) and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            raise

def validate_generated(result: Dict[str, object], row: pd.Series) -> tuple[str, str, str, List[str]]:
    title = normalize_text(result.get("title", ""))
    description = normalize_text(result.get("description", ""))
    keywords = result.get("keywords", [])

    if not isinstance(title, str) or not title:
        raise ValueError("The generated title is missing.")
    if len(title) > 70:
        title = title[:67].rstrip() + "..."
    if not isinstance(description, str) or not description:
        raise ValueError("The generated description is missing.")

    count = word_count(description)
    if count < 45 or count > 110:
        raise ValueError(f"The generated description has {count} words; it must contain 45 to 110.")
    if not isinstance(keywords, list) or len(keywords) < 3:
        raise ValueError("The generated keywords must contain at least 3 items.")
    cleaned_keywords = [normalize_text(keyword) for keyword in keywords if normalize_text(keyword)][:5]

    suspicious = forbidden_attribute_scan(title + " " + description, row)
    return title, description, "; ".join(cleaned_keywords), suspicious

st.set_page_config(page_title="Product Catalogue Description Writer", page_icon="🛍️", layout="wide")
st.title("Product Catalogue Description Writer")
st.caption("AI-44 | Streamlit + Groq API + Pandas")

uploaded_file = st.file_uploader("Upload a product catalogue CSV", type=["csv"])
tone = st.radio("Writing tone", ["Premium", "Friendly"], horizontal=True)

model = get_groq_model()

df: Optional[pd.DataFrame] = None
if uploaded_file is not None:
    try:
        df = pd.read_csv(uploaded_file)
    except Exception as exc:
        st.error(f"Could not read the uploaded CSV: {exc}")

if df is not None:
    errors, cleaned = validate_csv(df)
    if errors:
        for error in errors:
            st.error(error)
    else:
        st.subheader("Product preview")
        st.dataframe(cleaned.drop(columns=["_missing_key_attributes"], errors="ignore"), use_container_width=True)

        missing_count = int((cleaned["_missing_key_attributes"] != "None").sum())
        incomplete = cleaned[cleaned["_missing_key_attributes"] != "None"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Total products", len(cleaned))
        c2.metric("Products with missing attributes", missing_count)
        c3.metric("Complete products", len(cleaned) - missing_count)

        if missing_count:
            st.warning("Generation is skipped for products flagged with missing key attributes.")
            with st.expander("View flagged products"):
                st.dataframe(
                    incomplete[["product_id", "category", "brand", "_missing_key_attributes"]],
                    use_container_width=True,
                )

        api_key = get_groq_api_key()
        if not api_key:
            st.info("Add GROQ_API_KEY to Streamlit Secrets or .env before generating descriptions.")

        if st.button("Generate descriptions", type="primary", disabled=not bool(api_key)):
            eligible = cleaned[cleaned["_missing_key_attributes"] == "None"].copy()
            if eligible.empty:
                st.error("No complete products are available for generation.")
            else:
                progress = st.progress(0)
                results: List[Dict[str, object]] = []
                failures: List[Dict[str, object]] = []

                for index, (_, row) in enumerate(eligible.iterrows()):
                    try:
                        result = call_groq(row, tone, api_key, model)
                        title, description, keywords, suspicious = validate_generated(result, row)
                        results.append({
                            "product_id": row["product_id"],
                            "category": row["category"],
                            "brand": row["brand"],
                            "original_title": "",
                            "generated_title": title,
                            "title_character_count": len(title),
                            "original_description": "",
                            "generated_description": description,
                            "description_word_count": word_count(description),
                            "keywords": keywords,
                            "tone": tone,
                            "status": "Pass",
                        })
                    except Exception as exc:
                        failures.append({"product_id": row["product_id"], "error": str(exc)})
                    progress.progress((index + 1) / len(eligible))

                if failures:
                    st.error("Some products could not be generated.")
                    st.dataframe(pd.DataFrame(failures), use_container_width=True)

                if results:
                    result_df = pd.DataFrame(results)
                    st.subheader("Before and after results")
                    st.dataframe(result_df, use_container_width=True)

                    st.subheader("Pandas summary")
                    summary = pd.DataFrame([{
                        "Generated": len(result_df),
                        "Failed": len(failures),
                        "Average title characters": round(result_df["title_character_count"].mean(), 1),
                        "Average description words": round(result_df["description_word_count"].mean(), 1),
                        "Minimum description words": int(result_df["description_word_count"].min()),
                        "Maximum description words": int(result_df["description_word_count"].max()),
                    }])
                    st.dataframe(summary, use_container_width=True)

                    csv_bytes = result_df.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        "Download generated catalogue CSV",
                        data=csv_bytes,
                        file_name="generated_product_catalogue.csv",
                        mime="text/csv",
                    )
