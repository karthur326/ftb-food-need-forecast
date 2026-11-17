-- DRAFT. Review with the team and FTB's Snowflake admin before running.
-- Design notes: docs/feedback-design.md

-- 1) Human feedback from FTB staff. Append-only: a row is never edited by the dashboard,
--    only the review columns are updated by the data team.
CREATE TABLE IF NOT EXISTS FTB.GOLD.FORECAST_FEEDBACK (
    FEEDBACK_ID     VARCHAR       NOT NULL DEFAULT UUID_STRING(),
    SUBMITTED_AT    TIMESTAMP_NTZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    SUBMITTED_BY    VARCHAR,                -- user principal from the form/app, not free text
    GEO_LEVEL       VARCHAR       NOT NULL, -- COUNTY | ZIP | TRACT
    GEO_ID          VARCHAR       NOT NULL, -- county FIPS, ZIP, or 11-digit tract GEOID, as text
    PERIOD_START    NUMBER(4,0)   NOT NULL, -- first calendar year the feedback covers
    PERIOD_END      NUMBER(4,0)   NOT NULL, -- last calendar year (inclusive)
    MEASURE         VARCHAR       NOT NULL, -- same codes as FORECAST_OUTPUT.MEASURE
    SCENARIO        VARCHAR       NOT NULL DEFAULT 'BASELINE',
    MODEL_VERSION   VARCHAR,                -- version the user was looking at
    FORECAST_VALUE  NUMBER(18,4),           -- snapshot of the forecast shown, so later reruns can't change history
    PCT_DIFF        NUMBER(8,3)   NOT NULL, -- (reality - forecast) / forecast * 100; +4.0 means reality was higher
    CONFIDENCE      VARCHAR,                -- HIGH | MEDIUM | LOW
    BASIS           VARCHAR,                -- DISTRIBUTION_RECORDS | AGENCY_REPORTS | CALLS_211 | STAFF_JUDGMENT | OTHER
    NOTE            VARCHAR,
    STATUS          VARCHAR       NOT NULL DEFAULT 'SUBMITTED', -- SUBMITTED | UNDER_REVIEW | ACCEPTED | DECLINED
    REVIEWED_BY     VARCHAR,
    REVIEWED_AT     TIMESTAMP_NTZ,
    REVIEW_NOTE     VARCHAR,
    CONSTRAINT PK_FORECAST_FEEDBACK PRIMARY KEY (FEEDBACK_ID)  -- informational in Snowflake
);

-- 2) Automatic accuracy: forecast vs what actually happened, filled by a pipeline as actuals land
--    (for example distribution from the ERP data in BRONZE, rolled up to calendar years). This is the ground truth;
--    human feedback is a supplement.
CREATE TABLE IF NOT EXISTS FTB.GOLD.FORECAST_ACCURACY (
    GEO_LEVEL      VARCHAR NOT NULL,
    GEO_ID         VARCHAR NOT NULL,
    FORECAST_YEAR  NUMBER(4,0) NOT NULL,
    MEASURE        VARCHAR NOT NULL,
    SCENARIO       VARCHAR NOT NULL,
    MODEL_VERSION  VARCHAR NOT NULL,
    FORECAST_VALUE NUMBER(18,4),
    LOWER          NUMBER(18,4),
    UPPER          NUMBER(18,4),
    ACTUAL_VALUE   NUMBER(18,4),
    PCT_ERROR      NUMBER(8,3),            -- (actual - forecast) / forecast * 100
    IN_INTERVAL    BOOLEAN,                -- actual between LOWER and UPPER
    COMPUTED_AT    TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- 3) What the dashboard reads for the "reported corrections" preview
CREATE OR REPLACE VIEW FTB.GOLD.V_FORECAST_FEEDBACK_ACTIVE AS
SELECT *
FROM FTB.GOLD.FORECAST_FEEDBACK
WHERE STATUS IN ('SUBMITTED', 'UNDER_REVIEW', 'ACCEPTED');

-- 4) Feedback vs measured error, side by side (is staff judgment biased? which areas are repeatedly off?)
CREATE OR REPLACE VIEW FTB.GOLD.V_FEEDBACK_VS_ACTUAL AS
SELECT f.FEEDBACK_ID, f.GEO_LEVEL, f.GEO_ID, f.MEASURE, f.PERIOD_START, f.PERIOD_END,
       f.PCT_DIFF AS REPORTED_PCT_DIFF,
       AVG(a.PCT_ERROR) AS MEASURED_PCT_ERROR,
       COUNT(a.FORECAST_YEAR) AS YEARS_WITH_ACTUALS
FROM FTB.GOLD.FORECAST_FEEDBACK f
LEFT JOIN FTB.GOLD.FORECAST_ACCURACY a
  ON a.GEO_LEVEL = f.GEO_LEVEL AND a.GEO_ID = f.GEO_ID AND a.MEASURE = f.MEASURE
 AND a.FORECAST_YEAR BETWEEN f.PERIOD_START AND f.PERIOD_END
GROUP BY ALL;

-- Write access for the form's service identity only (placeholder names):
-- GRANT INSERT ON TABLE FTB.GOLD.FORECAST_FEEDBACK TO ROLE FTB_FEEDBACK_WRITER_ROLE;
-- GRANT SELECT ON ALL VIEWS IN SCHEMA FTB.GOLD TO ROLE FTB_REPORTER_ROLE;
