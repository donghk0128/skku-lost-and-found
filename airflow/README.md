# Raw synchronization and analytics execution

This Airflow 3.3.1 setup loads selected PostgreSQL columns into BigQuery Raw, then runs dbt models and tests. It uses a separate Compose configuration from the application services.

[Project documentation](../README.md)

## Data flow and execution contract

```text
begin_analytics → Sync five Raw tables → build_analytics(dbt build)
    RUNNING                              READY or FAILED
```

The DAG ID is `skku_raw_sync`, scheduled `@daily`. With `catchup=True`, it can process missed intervals from 2026-11-25 UTC. It allows one active DAG run and one task at a time and starts paused when first created.

The source tables are `event_logs`, `posts`, `return_pairs`, `recommendation_runs`, and `recommendation_items`. Passwords, tokens, email addresses, chat content, free-text post content, photos, coordinates, and embeddings are not queried. The restricted event `properties` are loaded as JSON strings.

The initial load is full; subsequent loads use incremental MERGE with a one-day overlap. A complete key scan within the same source snapshot propagates hard deletes, while soft-deletion timestamps remain in `deleted_at`. Each table is checked for row counts, duplicate keys, and key differences in both directions.

## Configuration

Copy [.env.example](./.env.example) to `airflow/.env`.

| Variable | Purpose |
|---|---|
| `SOURCE_DATABASE_URL` | PostgreSQL connection with read access to the five source tables |
| `GCP_PROJECT_ID` | BigQuery project |
| `BIGQUERY_DATASET` | Raw dataset |
| `BIGQUERY_ANALYTICS_DATASET` | Dataset for dbt models and `pipeline_status` |
| `BIGQUERY_LOCATION` | Region shared by both datasets |
| `AIRFLOW_JWT_SECRET` | Execution authentication secret shared by all Airflow services |
| `GCP_ADC_FILE` | Host ADC file path, mounted read-only into containers |

Prepare the BigQuery datasets, permissions, and read-only source database account first. Airflow and application Compose use separate networks, so the source address must be reachable from the Airflow containers. The application's `db` service name is not directly available there.

Access boundaries, exported fields, and deletion propagation are described in the [Raw data contract](../docs/analytics/airflow-bigquery-raw.md).

## Execution

Copy and populate the environment file from the repository root, then start the services.

```powershell
Copy-Item airflow/.env.example airflow/.env
cd airflow
docker compose up -d --build
docker compose ps
docker compose exec airflow-scheduler airflow dags list
```

The UI is available at `http://127.0.0.1:8080`. For the first run, manually trigger `skku_raw_sync` in the UI with `{"full_refresh": true}`. Enabling the schedule also processes missed intervals under the `catchup` policy above. `airflow-init` exits after migrating the metadata database.

Services include the metadata PostgreSQL database, API server, scheduler, DAG processor, and initialization service. The `logs` mount in [compose.yaml](./compose.yaml) must be writable by the Airflow runtime user.

## Code and analytics documentation

- [dags/skku_raw_sync.py](./dags/skku_raw_sync.py): DAG, interval/full-refresh selection, and dependencies.
- [pipeline/sync.py](./pipeline/sync.py): Allowed tables/columns, extraction, MERGE, deletion, and validation.
- [pipeline/build.py](./pipeline/build.py): dbt execution and analytics status records.
- [tests/](./tests/): Synchronization, interval, and replay tests, plus probes for test datasets.
- [dbt README](../dbt/README.md), [dashboard README](../dashboard/README.md): Analytics outputs and queries.

If a Raw task fails, downstream dbt does not run and the latest status may remain `RUNNING`. dbt records `FAILED` on failure and `READY` on success. The dashboard queries Marts only when the latest status is `READY`.
