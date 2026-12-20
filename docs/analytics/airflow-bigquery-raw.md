# PostgreSQL to BigQuery Raw contract

Airflow copies an explicit field allowlist from the service database to BigQuery Raw. The [Airflow guide](../../airflow/README.md) owns configuration and execution; [sync.py](../../airflow/pipeline/sync.py) defines the exact columns, keys, and extraction queries.

## Export boundary

| Source | Key | Change timestamp | Exported data beyond the key |
|---|---|---|---|
| `event_logs` | `id` | `received_at` | User, visit, post, and recommendation IDs; event type; occurrence/receipt times; rank; restricted `properties` as a JSON string |
| `posts` | `id` | `updated_at` | Type, category, status, creation method, event interval, creation/update/deletion times |
| `return_pairs` | `id` | `COALESCE(confirmed_at, created_at)` | Room and lost/found post IDs, status, creation and confirmation times |
| `recommendation_runs` | `id` | `generated_at` | Source post ID, algorithm version, candidate count, generation time |
| `recommendation_items` | `run_id`, `candidate_post_id` | Parent run's `generated_at` | Rank, final/rule/semantic/text/category/time/location scores, color conflict, distance, and time gap |

Passwords, tokens, email, contact details, chat content, post titles/descriptions, location text/coordinates, image bytes/storage keys, embeddings, and raw search text are not extracted. IDs and the restricted event properties remain in Raw. Event collection rules are defined in the [event contract](./event-logging.md).

Raw includes pending and confirmed return rows and all stored event types, including `ai_image_submitted`. Consumers apply their own documented event and return-label filters.

## Access boundaries

- The source identity has schema access and read access to the five allowlisted tables. Extraction also enforces a read-only PostgreSQL transaction.
- The loader needs BigQuery job execution rights and write access scoped to the Raw and analytics datasets. The analytics dataset is required for dbt views and `pipeline_status` as well as Raw loading.
- Authentication uses Application Default Credentials (ADC). Local service-account impersonation and AWS-to-GCP Workload Identity Federation on EC2 support operation without service-account keys. Credential files are mounted read-only and kept outside Git.
- Dashboard readers need query access to analytics views, `pipeline_status`, and their referenced Raw data. Separately configured authorized views can limit direct Raw access. The [dashboard guide](../../dashboard/README.md) owns reader configuration.

## Synchronization and replay

A missing target or an explicit full refresh loads the whole source table. Incremental loads select changes from one day before the execution interval's start up to, but excluding, its end, then merge by the source key. Times are normalized to UTC. A manual run without an interval uses its trigger time as both interval endpoints before applying the overlap.

Each table reads changed rows and the complete current key set within one repeatable-read source snapshot. Missing source keys are removed from Raw. Validation checks target row count, key uniqueness, and key differences in both directions. These checks establish key consistency; they do not compare every field value. The five tables have separate snapshots and are not published as a single database transaction.

Replaying a window merges the same keys and repeats deletion reconciliation. It reads current source state rather than reconstructing a historical snapshot. Changes outside the selected window require a suitable replay interval or full refresh. A failed initial load removes its incomplete target so the next attempt performs a full load. Existing targets may be partly updated after a failure; the [analytics publication gate](./dbt-dashboard.md) prevents the dashboard from treating that execution as ready.

## Deletion and retention

Source hard deletes, including account withdrawal cleanup, propagate on the next successful synchronization. This is eventual deletion under the daily schedule, not immediate deletion at the time of withdrawal. Soft-deleted posts remain in Raw with `deleted_at`.

dbt models are views over Raw, so later queries reflect source removals after synchronization. Dashboard results may remain cached for up to five minutes. BigQuery storage recovery windows are separate from active-table deletion; this pipeline does not configure them or an age-based retention period.

Full key scans and deletion queries grow with source size. Validation data belongs in separate test datasets; production Raw is the input for service analytics.
