# FTB Food Need Forecast Map

Volunteer project (Capital One pro bono cycle) for Feeding Tampa Bay: a staff-only web page, attached to the
forecasting model, showing published and forecast food insecurity by census tract and county for the ten-county
Tampa Bay area.

## Run it

Needs Python 3 only, nothing to install.

```bash
python3 app/serve.py
```

Open the address it prints (port 8000, or the next free one). Feedback saves to `feedback/feedback.csv`; the accuracy report is at `/report`.

| Command | Result |
|---|---|
| `python3 app/build.py` | `output/forecast_map.html`, a single file that opens without a server (feedback is then downloaded by hand) |
| `python3 app/report.py` | `output/accuracy_report.html` and `output/accuracy_detail.csv` |

## Data folders

`model_runs/` and `actuals/` are tracked in git; `feedback/` and `output/` are not.

| Folder | What |
|---|---|
| `model_runs/<YYYY-MM-DD>/` | `county.csv` and `tract.csv` from one model run. **Add a new folder for each run; never overwrite an old one**, because it is the record the forecast is scored against |
| `actuals/` | Optional newer published figures, same columns as the model files with `record_type` = `actual` |
| `feedback/` | Staff feedback. Back this up; git does not. Downloaded feedback files also go here |
| `output/` | Built pages and reports (safe to delete) |

A fresh clone has the model runs but no feedback: copy `feedback/` over yourself.

## Next year

1. When the 2025 published figures arrive, add them (a new model run, or files in `actuals/`).
2. Run `python3 app/report.py`.

## Layout

| Path | What |
|---|---|
| `app/` | Page template, build, local server, report, map boundaries (`geo.json`, public Census data) |
| `docs/model-output.md` | Structure of the model files and open questions for the modeller |
| `docs/feedback-design.md` | How feedback and accuracy tracking work |
| `docs/data-sources.md` | What we know about each data source |
| `docs/forecast-output-contract.md`, `sql/` | Draft Snowflake versions of these tables, not used yet |
| `pipelines/` | Ingestion stubs (NetSuite, 211, public data) |

## Data handling

The GitHub repo is public. Model outputs are fine to commit; never commit feedback, client-level data or credentials.
