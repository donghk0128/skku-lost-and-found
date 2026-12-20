# Analytics models

These models transform five BigQuery Raw tables into service, recommendation, and return metrics. All models are views. After Airflow loads Raw successfully, `dbt build` creates the models and runs data tests.

[Project documentation](../README.md)

## Model structure

| Layer | Directory or file | Responsibility |
|---|---|---|
| Source | `models/sources.yml` | Raw tables, primary key checks, and required fields |
| Staging | `models/staging/` | Column and type normalization for the five sources |
| Intermediate | `models/intermediate/` | Valid recommendation impressions/clicks and return pairs confirmed by both participants |
| Mart | `models/marts/` | Daily, per-algorithm, and current-state dashboard aggregates |
| Test | `tests/`, `models/models.yml` | Reference, key, rank, and return-pair consistency |

## Output models

| Mart | Meaning |
|---|---|
| `mart_service_daily` | Usage events and observed users by KST date |
| `mart_recommendation_daily` | Candidate impression/click counts and click-to-impression ratio |
| `mart_algorithm_daily` | Recommendation impressions and clicks by algorithm version |
| `mart_confirmed_pair_rank` | Rank of each confirmed return pair in related recommendation runs |
| `mart_raw_health` | Source row counts and latest source timestamps |
| `mart_post_inventory` | Open, completed, deleted, and AI-assisted posts by lost/found type |
| `mart_recommendation_generation` | Recommendation runs and candidate counts by version |

Recommendation generation is distinct from actual impressions. Clicks divided by impressions is a candidate-event ratio, not a user conversion rate. Confirmed-pair ranks cover only recorded pairs and runs and do not represent service-wide Recall@K. The latest pipeline execution time is also distinct from the latest source change time.

## Configuration and execution

[profiles.yml](./profiles.yml) uses ADC-based OAuth. Configure `GCP_PROJECT_ID`, `BIGQUERY_DATASET` (Raw), `BIGQUERY_ANALYTICS_DATASET` (output), `BIGQUERY_LOCATION`, and BigQuery permissions. The profile is `skku_finder`, target is `prod`, and thread count is 1. Environment variables determine the actual target dataset.

[Airflow](../airflow/README.md) handles normal execution. `pipeline/build.py` writes to `/tmp/dbt-target` and `/tmp/dbt-logs` instead of the read-only project mount.

For independent execution, install the dbt dependencies defined in `airflow/requirements.txt`, configure the environment and ADC, and run from the repository root.

```sh
dbt build --project-dir dbt --profiles-dir dbt
```

Independent dbt execution does not update `pipeline_status`. Run the Airflow DAG to update the dashboard's availability state. Source deletions are reflected after the next successful Raw load and subsequent view queries.

## Related documentation

- [dbt and dashboard contract](../docs/analytics/dbt-dashboard.md): Metric definitions, quality gates, and interpretation limits.
- [Event definitions](../docs/analytics/event-logging.md): Collection semantics and return-pair criteria.
- [Dashboard](../dashboard/README.md): Mart presentation and status checks.
