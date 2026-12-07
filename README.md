# AI-44 Product Catalogue Description Writer

## Problem

Store owners need consistent catalogue titles and descriptions created from structured product attributes. This Streamlit application validates uploaded CSV data, sends only the relevant product attributes to Groq, checks AI output in Python, and exports publishable results.

## Dataset

The synthetic sample is stored at `data/products.csv`. It contains 72 products across footwear, clothing, electronics, home goods, and accessories. No real personal or confidential data is included.

Required columns:

- `product_id`
- `category`
- `brand`
- `material`
- `color`
- `size`
- `price`
- `features`

## AI workflow

1. Read and preview the uploaded CSV with Pandas and Streamlit.
2. Validate required columns and flag missing key attributes.
3. Exclude incomplete rows from API generation.
4. Send only one product row and required attributes to Groq.
5. Request one JSON object containing `title`, `description`, and `keywords`.
6. Validate JSON structure, title length, description word count, exactly five keywords, and attribute faithfulness in Python.
7. Display counts and a before/after table, then provide a CSV download.

## Prompts

Prompt files are available in `prompts/`. The app combines the supplied attributes with:

- Premium tone: `prompts/premium.txt`
- Friendly tone: `prompts/friendly.txt`

The model is configured by `GROQ_MODEL` and defaults to `llama-3.3-70b-versatile`.

## Setup

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `.env` locally or in Streamlit Community Cloud Secrets:

```toml
GROQ_API_KEY = "your-key"
GROQ_MODEL = "llama-3.3-70b-versatile"
```

Run locally:

```powershell
python -m streamlit run app.py
```

Never commit `.env` or API keys.

## Tests

Run unit tests:

```powershell
python -m pytest -q
```

Results are recorded in `test-log.md`, including at least 10 test inputs, edge cases, pass/fail status, and one prompt change/re-test.

## Responsible AI

- The prompt prohibits unverifiable claims and asks the model to use supplied attributes only.
- Python validates title and description limits and scans for suspicious unknown attribute vocabulary.
- The app excludes rows with missing key attributes rather than inventing values.
- Generated copy must still be reviewed before publication.
- The sample dataset is synthetic and contains no personal or confidential data.

## GitHub and deployment

Push this repository to GitHub and deploy `app.py` with Streamlit Community Cloud. Configure `GROQ_API_KEY` in Community Cloud app Secrets. Live app link: **Add after deployment**.
