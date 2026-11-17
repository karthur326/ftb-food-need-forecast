# FTB Food Need Forecast Map

Volunteer project (Capital One pro bono cycle) for Feeding Tampa Bay: an interactive
web page, attached to the forecasting model, that shows projected food insecurity across the Tampa Bay
area and surrounding counties.

## Status

Early. Data audit and mockup stage. Nothing here is production.

## Layout

| Path | What |
|---|---|
| `mockup/food-need-forecast-map-v2.html` | Current mockup: tract (default), ZIP and county views, accuracy feedback form. **Fake data.** Hidden geography switch: Shift+G or `?geo=tract|zip|county`. Built by `mockup/v2/build.py` |
| `mockup/` (other files) | Earlier county-only and ZIP-only mockups, kept for history |
| `docs/data-sources.md` | What we know (and don't) about each data source |
| `docs/forecast-output-contract.md` | Proposed table the model writes and the web page reads |
| `docs/feedback-design.md` | How staff accuracy feedback is captured, stored and used (draft) |
| `sql/` | Snowflake exploration queries and DDL for the forecast output and reporting role |
| `pipelines/` | Python ingestion stubs (NetSuite, 211, public data) |

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in
```

## Data handling

This repo must not contain real FTB data, client-level data, or credentials.
`data/`, `*.csv`, `*.parquet`, and `.env` are git-ignored. The mockup uses invented numbers only.
