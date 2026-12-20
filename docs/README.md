# Shared documentation

This directory defines data contracts, operating policies, and metrics shared by multiple modules. Feature APIs, installation, configuration, and execution commands are maintained in each area's README. The backend README links to feature API guides and the running server's OpenAPI schema.

[Project documentation](../README.md)

## Shared contracts and policies

| Document | Scope |
|---|---|
| [Events and return pairs](./analytics/event-logging.md) | Event meaning, identity, privacy, delivery guarantees, and confirmed return labels |
| [PostgreSQL to BigQuery Raw](./analytics/airflow-bigquery-raw.md) | Exported fields, access boundaries, synchronization, and deletion propagation |
| [dbt and dashboard](./analytics/dbt-dashboard.md) | Metric definitions, publication gate, freshness, and interpretation limits |
| [Image storage](./supabase-image-storage.md) | Shared post/chat storage, access control, and asynchronous cleanup |

The analytics flow is `Service DB → Airflow → BigQuery Raw → dbt views → Streamlit`.

## Area guides

- [Backend](../backend/README.md): Feature APIs, configuration, migrations, and workers.
- [Frontend](../frontend/README.md): Screens, API integration, and mobile/web development.
- [Airflow](../airflow/README.md): DAG configuration and execution.
- [dbt](../dbt/README.md): Model structure and data tests.
- [Dashboard](../dashboard/README.md): Dashboard configuration and execution.
- [Deployment](../deploy/README.md): Server services and updates.

Recommendation datasets and experiment results are maintained in the [evaluation guide](../backend/evaluation/README.md).
