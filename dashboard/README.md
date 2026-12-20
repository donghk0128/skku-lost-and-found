# Analytics dashboard

This Streamlit app reads dbt Marts from BigQuery and displays posts, usage, recommendation generation, impressions, clicks, and return pairs. English is the default language; users can switch to Korean at the top of the page.

[Project documentation](../README.md)

## Views and data contract

- Posts by status and type, including AI-assisted post counts.
- Recommendation runs and candidate counts by algorithm version.
- Usage events and observed users by KST date.
- Recommendation impressions, clicks, and click-to-impression ratio.
- Recommendation rank aggregates for confirmed return pairs.
- Raw table row counts and latest source timestamps.

The app queries the seven Marts described in the [dbt README](../dbt/README.md) and `pipeline_status`. It reads results only when the latest pipeline status is `READY`, and displays unavailable states, empty data, and executions older than 36 hours. Mart queries are cached for 5 minutes, with a separate cache entry when the latest success timestamp changes. Datasets whose names contain `_test_` display a synthetic-data notice.

## Configuration and execution

Copy [.env.example](./.env.example) to `dashboard/.env` and populate its values.

| Variable | Purpose |
|---|---|
| `GCP_PROJECT_ID` | BigQuery project |
| `BIGQUERY_ANALYTICS_DATASET` | Dataset containing Marts and the status table |
| `BIGQUERY_LOCATION` | Query region |
| `GCP_ADC_FILE` | Host ADC file path |

The ADC identity needs query access to the Marts, status table, and Raw data referenced by the views, plus permission to run BigQuery jobs. Separately configured authorized views can isolate source-data permissions. The credential file is mounted read-only. The Airflow DAG must create the models and status table first.

Copy the configuration file and start the app from the repository root.

```powershell
Copy-Item dashboard/.env.example dashboard/.env
cd dashboard
docker compose up -d --build
```

Open `http://127.0.0.1:8501` in a browser. Runtime configuration is in [compose.yaml](./compose.yaml), and the application is [app.py](./app.py). For direct Python execution, install `requirements.txt`, configure ADC, and run `streamlit run app.py`.

## Interpreting metrics

Events may be lost, and recommendation generation is distinct from screen impressions. Confirmed return pairs are not a representative sample of all returns and do not establish service-wide accuracy. The [analytics guide](../docs/analytics/dbt-dashboard.md) explains the metrics; [Airflow](../airflow/README.md) describes ingestion.
