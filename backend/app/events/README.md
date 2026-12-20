# Usage events

This module stores actions from service screens and backend feature-completion events. The resulting `event_logs` feed Airflow Raw loading and dbt aggregation.

[Backend documentation](../../README.md)

## API

Send a Bearer access token and JSON body to `POST /api/v1/events`. The response is `202` with `event_id` and `accepted`.

Required fields are `event_id` (UUID), `event_type`, and `occurred_at` (an ISO 8601 timestamp with a time zone). Additional context depends on the event type.

| Client event | Required context |
|---|---|
| `screen_view` | `screen`, `visit_id` |
| `post_view` | `post_id`, `visit_id` |
| `search_applied`, `filter_applied` | Optional flags indicating search/filter usage |
| `recommendation_impression`, `recommendation_click` | `visit_id`, `run_id`, `source_post_id`, `candidate_post_id`, `rank` |

Recommendation events are checked against the recorded run, candidate, rank, and source post owner. Arbitrary event properties and raw search text are not accepted. Repeated event IDs are not stored twice; duplicates or storage failures may return `accepted=false`.

Business events such as post creation/completion, chat creation, return completion, and pair confirmation are recorded separately after the corresponding service operation succeeds. Event storage failures do not fail the original user action, so aggregates may be incomplete.

## Key files and related documentation

- [router.py](./router.py): Authentication and recommendation event context checks.
- [schemas.py](./schemas.py): Allowed events and input fields.
- [service.py](./service.py), [model.py](./model.py): Deduplication and persistence.
- [Event and return-pair definitions](../../../docs/analytics/event-logging.md): Aggregation semantics and collection scope.
- [Airflow](../../../airflow/README.md), [dbt](../../../dbt/README.md): Loading and analytics models.
