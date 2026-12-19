# Documentation guide

This directory covers API contracts and data flows spanning multiple areas. Start with each area's README for its responsibilities, code structure, and setup.

[Project documentation](../README.md)

## Area guides

- [Backend](../backend/README.md): Authentication, accounts, posts, recommendations, chat, notifications, events, and AI drafts.
- [Frontend](../frontend/README.md): Screen structure and API integration.
- [Airflow](../airflow/README.md): Raw loading and analytics execution.
- [dbt](../dbt/README.md): Models and data tests.
- [Dashboard](../dashboard/README.md): Mart queries and presentation.
- [Deployment](../deploy/README.md): Server configuration and service updates.

## Detailed topics

- [Backend API](./api/backend-api.md): Detailed requests and responses for accounts, posts, recommendations, and other features. The running API's `/docs` provides the full current schema.
- [Event logs and return pairs](./analytics/event-logging.md): Collected events and confirmed return data.
- [Airflow to BigQuery Raw](./analytics/airflow-bigquery-raw.md): Source field scope, authentication, deletion propagation, and replay.
- [dbt and dashboard](./analytics/dbt-dashboard.md): Analytics models, metrics, and validation scope.
- [Supabase image storage](./supabase-image-storage.md): Image storage and migration of existing references.

The analytics flow is `Service DB → Airflow → BigQuery Raw → dbt → BigQuery Mart → Streamlit`. Recommendation evaluation datasets and experiment interpretations are documented in the evaluation guide linked from the backend README.
