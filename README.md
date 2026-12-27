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

**Before you start,** you need:
- A Databricks workspace (built on [Free Edition](https://www.databricks.com/learn/free-edition))
- A [free EIA API key](https://www.eia.gov/opendata/register.php), which arrives by email
- The Databricks CLI, signed in to your workspace

**Choosing a catalog name.** The steps use `de_dev`, but any name works. If you
choose another, use it wherever you see `de_dev` below, and enter it as the
`catalog` parameter in each notebook. Look for parameters in the **Parameters**
panel (the `{ }` icon in the left sidebar) or, in the older layout, at the top of
the notebook. If you don't see them, run the cell that creates them first.

### Part 1: Set up

**1. Create a catalog.** In Catalog Explorer, create a catalog named `de_dev`.

**2. Get the code.** Clone this repo into your workspace as a Git folder.

**3. Create the schemas.** Run `notebooks/00_setup`.

*Check:* your catalog now has `bronze`, `silver` and `gold` schemas, and `bronze`
has a volume named `landing`.

**4. Store your API key.** From a terminal:
```bash
databricks secrets create-scope de-hands-on
databricks secrets put-secret de-hands-on eia-api-key
```
*Check:* `databricks secrets list-secrets de-hands-on` shows `eia-api-key`.

### Part 2: Load and clean the data

**5. Load the sample well data.** Run `notebooks/week03_bronze`.

*Check:* the log shows 10 rows for `well_production` and 3 for `water_injection`.
`eia_wti` is skipped, because prices come next.

**6. Load the oil prices.** Open `notebooks/scenarios/backfill_wti`, set the
`start_date` parameter to `2026-10-26`, and run it.

*Check:* the run summary lists `eia_wti` as succeeded.

**7. Build Silver.** Run `notebooks/week06_silver`.

*Check:* the log shows `Production: 6 valid, 4 rejects`.

### Part 3: Build Gold

**8. Create the pipeline.** Go to **Jobs & Pipelines → Create → ETL pipeline** and set:

| Setting | Value |
|---|---|
| Root folder | The repo folder |
| Source code | `pipelines/gold_pipeline.py` |
| Default catalog | `de_dev` |
| Default schema | `gold` |
| Configuration | `catalog` = `de_dev` |

The default catalog and the `catalog` configuration must match.

**9. Run it.** Click **Dry run** to check the setup, then **Run pipeline**.

*Check:* open the latest run from **Jobs & Pipelines**. The graph shows three green
tables: `daily_production` with 4 records, `daily_well_revenue` with 6 and
`well_summary` with 2.

### Part 4: Automate it

**10. Create the job.** Go to **Jobs & Pipelines → Create → Job**. Add a job
parameter `catalog` = `de_dev`, then these tasks, each depending on the one before:

| Task | Runs |
|---|---|
| `run_tests` | Notebook `notebooks/run_tests` |
| `ingest` | Notebook `notebooks/week04_api` |
| `silver` | Notebook `notebooks/week06_silver` |
| `gold` | The pipeline from step 8 |

**11. Run it.** Click **Run now** and open the run.

*Check:* all four tasks turn green. Add a schedule if you want it to run daily.

### Part 5: See a correction flow through

**12. Land a corrected file.** Run `notebooks/scenarios/land_correction`, then run the job again.

*Check:* `daily_well_revenue` goes from 6 records to 7, because a reading rejected
as negative now has a valid value.

The job and pipeline are set up by hand for now. Declarative Automation Bundles
will automate this next.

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