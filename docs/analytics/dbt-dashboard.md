# Analytics metrics and publication contract

dbt transforms five Raw tables into views consumed by Streamlit. Model structure and execution belong in the [dbt guide](../../dbt/README.md), and dashboard configuration belongs in the [dashboard guide](../../dashboard/README.md).

## Metric definitions

Daily event metrics use `occurred_at` in `Asia/Seoul`.

| Mart | Definition |
|---|---|
| `mart_service_daily` | Daily screen/post views, post creation, searches, filters, chat starts, confirmed return events, and pair confirmations; distinct users across all stored event types |
| `mart_recommendation_daily` | Recorded candidate impressions, clicks, and clicks divided by impressions |
| `mart_algorithm_daily` | The same impression/click metrics grouped by the recorded algorithm version |
| `mart_confirmed_pair_rank` | One row per confirmed pair and related recommendation run; the counterpart's rank, or NULL when absent |
| `mart_raw_health` | Row count and latest source timestamp for each Raw table |
| `mart_post_inventory` | Open, completed, soft-deleted, AI-assisted, and total Raw posts by lost/found type; soft-deleted posts are excluded from open, completed, and AI-assisted counts |
| `mart_recommendation_generation` | Stored runs, candidate rows, average candidates per run, and runs without candidates by algorithm version |

Recommendation impressions/clicks are joined only when run, source post, candidate, and rank match. Clicks per impression is a candidate-event ratio; it is NULL when impressions are zero and is not a user conversion rate. Repeated clicks may occur after a candidate's single impression for that visit.

`active_users_with_events` counts users with any event, including AI quota attempts, even when the event has no dedicated activity counter. Missing analytics events can understate observed usage. Recommendation generation counts persisted run records; reused run IDs mean they are neither request counts nor actual impressions.

`return_completed` and `chat_started` have no recommendation `run_id`, so the dashboard does not attribute chat or return outcomes to recommendation clicks. New sign-ups and embedding success rates also have no source data in the five Raw tables.

## Confirmed-pair interpretation

`int_confirmed_pairs` requires `CONFIRMED`, a confirmation timestamp, and both lost/found post IDs. `mart_confirmed_pair_rank` joins runs whose source is either post and looks for the counterpart among the recorded candidates. Pairs without any related run are absent. Runs are not filtered to those generated before confirmation.

These are participant-confirmed labels with missing-label and timing limitations. Their ranks do not measure service-wide Recall@K or prospective recommendation performance. The [event and return contract](./event-logging.md) defines collection semantics; controlled recommendation evaluation is maintained in the [evaluation guide](../../backend/evaluation/README.md).

## Publication and freshness

The Airflow DAG records `RUNNING` before loading Raw. dbt runs only after all five Raw tasks succeed. A successful dbt build records `READY`; a dbt failure records `FAILED`. A failed Raw task prevents dbt execution and can leave the latest status as `RUNNING`. Running dbt independently does not update this status.

dbt checks source keys and required fields, references, candidate keys/ranks, recommendation event context, and confirmed-pair consistency. Streamlit reads Marts only when the latest `pipeline_status` entry is `READY`. An unavailable status or a failed Mart query stops result display. This gate checks the latest status; it does not create an immutable analytics snapshot.

Mart queries are cached for five minutes, with a new cache entry when the latest successful status timestamp changes. A success older than 36 hours produces a warning while results remain visible. `pipeline_status.recorded_at` measures pipeline freshness; `mart_raw_health.latest_source_at` measures source changes and may legitimately be old. Empty Raw tables have a count of zero and a NULL latest timestamp.

Source deletion reaches the views after [successful Raw synchronization](./airflow-bigquery-raw.md). Cached dashboard results may persist until expiration or a new success timestamp. Dataset names containing `_test_` trigger a synthetic-data notice. The existing [synthetic Raw fixture](./synthetic-raw-fixture.sql) is test data tied to its named test dataset, not production input or evidence of service accuracy.
