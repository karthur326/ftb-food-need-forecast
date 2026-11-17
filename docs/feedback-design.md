# Forecast accuracy feedback (DRAFT)

Ask from FTB: let staff pick an area (county, ZIP or tract) and say "the forecast for 2027 was about 4% too low".
The mockup (`mockup/food-need-forecast-map-v2.html`) shows the form, a log, and a preview of corrections on the map.
Grain is annual (FTB wants long-term decisions), so feedback covers a range of calendar years.

## Principles

1. **Feedback is a signal, not ground truth.** It is subjective and sparse. It is recorded and reviewed, never
   fed straight into the model.
2. **Measure accuracy automatically too.** Once actuals land (for example distribution from the ERP data in
   BRONZE, rolled up to calendar years) compute forecast vs actual in `FORECAST_ACCURACY`. That is the real accuracy metric; staff feedback
   explains and supplements it.
3. **Snapshot what the user saw.** Each row stores the model version and forecast value shown, so later model reruns
   do not rewrite history.
4. **Append-only.** The dashboard inserts rows; only the data team changes review columns.
5. **Hierarchy.** County feedback applies to areas inside the county in the preview. The model team decides whether to
   reconcile tract, ZIP and county forecasts so they sum consistently.

## Data flow

```
model pipeline --> FTB.GOLD.FORECAST_OUTPUT --> export step or API --> web page (map, trend, table)
web page: feedback form --> POST /api/feedback --> FTB.GOLD.FORECAST_FEEDBACK
actuals pipeline --> FTB.GOLD.FORECAST_ACCURACY
web page reads feedback and accuracy back (log, markers on the trend chart, review view)
data team reviews: status SUBMITTED -> UNDER_REVIEW -> ACCEPTED / DECLINED
```

Tables and views: `sql/20_forecast_feedback.sql`. County feedback must store the 5-digit county FIPS in `GEO_ID`
(the mockup stores the county name); the page maps FIPS back to a name.

## How the model can use it (after review)

- **Monitoring:** areas and periods where reported and measured error repeatedly agree flag a real bias.
- **Bias correction:** accepted feedback becomes a multiplicative adjustment or prior for that area and season in the
  next run, with limits and decay so one report cannot dominate.
- **Missing drivers:** notes ("shelter closed", "plant layoff") point to features to add.
- **Not for training targets:** the target stays measured data.

## Implementation options

Current direction: the page is a build output. Whenever the model runs, a build step turns the forecast tables plus
boundary geometry into one self-contained HTML file (`mockup/v2/build.py` is the prototype). Audience is FTB staff only.
Hosting is undecided. A static file cannot write to Snowflake by itself, so the feedback form's submit target is the
open design point:

| Option | Effort | Notes |
|---|---|---|
| A. Page posts to a small endpoint (for example FastAPI or a serverless function) that inserts into `FORECAST_FEEDBACK` | Low to medium | Cleanest. Needs somewhere to host the endpoint and a login so `SUBMITTED_BY` is real |
| B. No backend: page saves entries locally and offers "download feedback file" (JSON/CSV); staff drop it in a shared place; the model pipeline loads it | Low | Works with a plain static file. Manual step, no live shared log |
| C. Link out to a form (Microsoft Forms) prefilled with area and year | Low | Separate tool; loses the in-page markers unless synced back |

Recommendation: keep the table schema as the contract and make the endpoint a config value in the template (if empty, fall
back to B). Decide hosting after we know where the model runs.

## Open questions for FTB

- Where will the model run, and where can the generated page (and an endpoint, if any) be hosted? (undecided)
- Staff only: how do they sign in, so we know who submitted feedback?
- How often should the data team review it (weekly, monthly)?
- Is a percentage difference enough, or do staff want to enter an actual number?
- Should feedback be visible to all dashboard viewers or only staff?
