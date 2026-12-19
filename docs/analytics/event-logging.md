# Events and confirmed return pairs

`event_logs` supplies analytics events and the persistent counter for AI image quotas. The [events API guide](../../backend/app/events/README.md) defines request formats; the [chat guide](../../backend/app/chat/README.md) defines return operations.

## Event meanings

| Event | Recorded meaning |
|---|---|
| `screen_view` | A visit to a tracked home, chat, own-posts, or post-creation screen; chat is recorded after room data is available |
| `post_view` | Post details have been displayed during a screen visit |
| `post_created` | A manual or AI-assisted post was saved successfully |
| `search_applied`, `filter_applied` | Applied conditions changed and the post list loaded successfully |
| `recommendation_impression` | A candidate was at least 50% visible for at least 500 ms; recorded once per candidate per visit |
| `recommendation_click` | A recommendation card was pressed |
| `chat_started` | A new room was created; reconnecting to an existing room is excluded |
| `post_completed` | The author directly completed a post |
| `return_completed` | The other participant confirmed a return request, including returns without a second post |
| `match_confirmed` | A confirmed return links both a lost post and a found post |
| `ai_image_submitted` | One validated image attempt consumed the user's daily AI allowance |

## Identity, time, and privacy

- `id` deduplicates events. Clients generate a UUID and reuse it when retrying after token refresh. Business event IDs are derived from the event type and resource ID. AI quota rows use one UUID per image.
- `user_id` identifies the authenticated user. `visit_id` is a temporary screen-visit UUID. Post IDs, `run_id`, and `rank` preserve the relevant context.
- `occurred_at` is the client action time or the server-side event time. `received_at` is the server receipt time. Client clock differences can affect daily activity attribution.
- Client `properties` contain only a screen name, category ID, and condition-usage flags. Business properties describe creation/completion methods or return confirmation. Raw search text, post content, location text, chat content, email, IP addresses, and device identifiers are excluded.

Recommendation events must match a stored run, candidate, and rank, and the source post must belong to the user. Identical recommendation inputs may reuse a `run_id` while scores are recomputed; a run record is not evidence of an impression.

## Delivery and quota behavior

Client analytics are best effort: network failures may lose events, and there is no durable retry queue. Business events are attempted separately after the main operation commits, so logging failure does not undo the operation. Counts can understate actual activity.

AI quota accounting commits `ai_image_submitted` rows before provider execution and counts them by `received_at` from midnight in `Asia/Seoul`. Provider failures do not refund consumed attempts. This accounting is required for the AI request and is not best-effort analytics. Limits and request concurrency are documented in the [AI guide](../../backend/app/ai/README.md#configuration-and-request-limits).

## Return labels and deletion

A return request starts as `PENDING`; another participant must confirm it to become `CONFIRMED`. The requester's eligible opposite-type post may be linked when proposing or confirming. Confirmation completes the original post and any linked counterpart while existing conversations remain available.

Confirmation without a second post records `return_completed` but no `match_confirmed`. Direct post completion and chat closure do not establish a matched pair. dbt accepts a return label only when the row is `CONFIRMED`, has `confirmed_at`, and contains both post IDs.

Confirmed pairs are participant reports, not independently verified handovers. Unreported returns are missing, so pair-based ranks cannot establish service-wide recommendation accuracy.

Account deletion removes the user's events, events referencing their posts, and related return pairs. The application has no automatic age-based event purge. Any retention policy must preserve current-day quota accounting and coordinate source deletion with [Raw synchronization](./airflow-bigquery-raw.md) and [dashboard caching](./dbt-dashboard.md).
