# Well Production Lakehouse on Databricks

This project shows how config-driven ingestion works in an end-to-end lakehouse,
from raw files and an API to analytics-ready tables.

It takes daily well production and WTI oil prices through Bronze, Silver and Gold
layers, ending in estimated daily revenue per well. New file-based sources are
added through a config file rather than new ingestion code. The pipeline runs as
a scheduled Databricks job, and automated tests must pass before any data is
ingested.

> **About the data:** WTI prices are real, from the U.S. Energy Information
> Administration (EIA) API. The well production data is made up, with deliberate
> errors to exercise the pipeline. Revenue figures are illustrative only.

## Architecture

```mermaid
flowchart LR
    CSV["Well production<br/>CSV files"] --> B
    JSON["Water injection<br/>JSON file"] --> B
    API["WTI prices<br/>EIA API"] --> B

    B["Bronze<br/>everything, as received"] --> S["Silver<br/>typed, cleaned, deduplicated"]
    S --> G["Gold<br/>daily production, well summary,<br/>daily well revenue"]
    S -.-> R["Rejects<br/>bad rows, each with a reason"]
```

| Layer | What it does | Built with |
|---|---|---|
| Bronze | Keeps every record as it arrived, with its source file and load time | Auto Loader, driven by `config/sources.yml` |
| Silver | Converts types, removes duplicates, applies corrections and sets aside bad rows | PySpark and Delta `MERGE` |
| Gold | Produces daily totals, well summaries and estimated revenue | Declarative pipeline with data quality checks |

Water injection data currently stops at Bronze.

### The daily job

Tests run first. If any test fails, nothing is ingested.

![Job with four tasks: run_tests, ingest, silver and gold](docs/images/job.png)

### The Gold pipeline

Each table is declared as a query, and Databricks works out the dependencies.

![Gold pipeline: two Silver tables feeding three materialized views](docs/images/gold_pipeline.png)

## What this project demonstrates

**Config-driven ingestion.** File sources are described in `config/sources.yml`:
name, format, folder and target table. One function loads them all, so adding a
file source to Bronze means a few lines of config, not a new notebook. If one
source fails, the others still load, and the job reports the failure at the end.

**Modular, tested code.** The logic lives in small functions in `src/`, and the
notebooks and pipeline just import and connect them. That makes each function
testable on its own. The 17 tests run as the first step of the daily job, so
broken logic stops the run before it touches any data.

**Corrections handled end to end.** When a source resends a figure, Bronze keeps
both versions and Silver uses the latest. In the included scenario, a corrected
file changes one well's volume from 120.5 to 121.0 barrels and replaces an
impossible negative reading, and both changes carry through to Gold.

**Prices matched to the right day.** Oil is produced every day, but WTI is only
priced on trading days. Each production day uses the latest price on or before
it, so a Sunday uses Friday's price and a future price is never used.

**Also included**
- API calls that retry temporary failures with increasing waits, and stop at once on errors like a bad key
- An API key held in a Databricks secret scope and kept out of error messages
- Reruns and backfills that don't create duplicates in Silver or Gold
- Bad rows set aside in a rejects table, each with a reason
- Gold tables built by a declarative pipeline with data quality checks
- Structured logging throughout: every run records what was fetched, which files landed, row counts per table, and what succeeded, failed or was skipped

## Project structure

```
config/       source definitions (sources.yml)
src/          the logic: API client, landing, Bronze, Silver and Gold functions
notebooks/    thin notebooks that connect the functions
  scenarios/  a source correction and a price backfill
  archive/    early learning notebooks
pipelines/    the declarative Gold pipeline
tests/        17 pytest tests
docs/images/  screenshots
course/       early Python exercise
```

## How to run it

You need a Databricks workspace (built on [Free Edition](https://www.databricks.com/learn/free-edition)) and a [free EIA API key](https://www.eia.gov/opendata/register.php), which arrives by email.

1. Create a catalog named `de_dev`, and clone this repo as a Databricks Git folder.
2. Run `00_setup` to create the schemas and landing volume.
3. Store your API key using the Databricks CLI:
   ```bash
   databricks secrets create-scope de-hands-on
   databricks secrets put-secret de-hands-on eia-api-key
   ```
4. Run `week03_bronze` to load the sample well data.
5. Run `scenarios/backfill_wti` with `start_date` set to `2026-10-26` to load prices.
6. Run `week06_silver`.
7. Create an ETL pipeline from `pipelines/gold_pipeline.py`, with the repo as its root folder, `de_dev.gold` as its default location, and `catalog` = `de_dev` in its configuration. Then run it.
8. Create a job with four tasks: `run_tests`, `week04_api`, `week06_silver`, then the Gold pipeline.

To see a correction flow through, run `scenarios/land_correction`, then the job.

The job and pipeline are set up by hand for now. Declarative Automation Bundles will automate this next.

## Known limits and what's next

**Known limits**
- If a valid row is later corrected to an invalid value, the correction goes to the rejects table but the old value stays in Silver.
- Silver rereads all of Bronze on every run. That is fine at this size, but not at scale.
- Water injection data stops at Bronze.
- The job and pipeline are set up by hand.

**What's next**
1. Close the Silver correction gap by flagging values that a later correction has called into question.
2. Rebuild Bronze, Silver and Gold as a single declarative pipeline that
   processes only new data.
3. Deploy through development, test and production with Declarative Automation Bundles and GitHub Actions.
4. Extend Gold into a star schema, with a Power BI semantic model and report on top.