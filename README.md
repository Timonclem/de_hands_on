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
