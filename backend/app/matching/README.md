# Matching recommendations

Lost posts receive recommendations for found posts, and found posts for lost posts. Candidates must be undeleted and `OPEN`. Ranking combines item text, category, time, and location rules with optional text embeddings.

[Backend documentation](../../README.md)

## API

Paths are relative to `/api/v1`.

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| `GET` | `/posts/mine` | Required | Select a source from the user's `OPEN` posts; `post_type` is required |
| `GET` | `/posts/{post_id}/ranked-candidates` | Required | Ranked candidates for the user's source post |
| `GET` | `/posts/{post_id}/recommendations` | Public | Top recommendations for the detail screen |

The ranked-candidates API applies [shared post filters](../posts/README.md#search-and-lists) to the user's `OPEN` source post and ranks all eligible candidates. It accepts `limit` (default 20, maximum 100) and `offset`. Responses contain `source_post_id`, `run_id`, `algorithm_version`, `items`, `total`, `limit`, and `offset`. Each item includes `post`, `rank`, `score`, `rule_score`, `semantic_score`, and `reasons`.

Detail recommendations accept `limit` (default 5, maximum 20). They rerank the top 50 rule-scored candidates using the hybrid score and return `source_post_id` and `items[{post, score}]`. A completed source post returns an empty list.

## Scoring

The current algorithm version is `hybrid-v8`. Scores are ranking values, not probabilities that two posts describe the same item.

| Signal | Default weight within the rule score | Basis |
|---|---|---|
| Text | 0.15 | Text similarity across title, item name, and description |
| Category | 0.25 | Category agreement |
| Time | 0.30 | Interval overlap and the direction from loss to finding |
| Location | 0.30 | Canonical location IDs, coordinates, buildings, floors, rooms, and details |

When compatible embeddings are available, the score combines rule and semantic scores with weights of 0.5 each. Explicit color conflicts incur a 0.25 penalty. Posts without embeddings use rule scores. [scoring.py](./scoring.py) defines details such as reweighting when no location evidence exists; [ranking.py](./ranking.py) implements the final ranking.

Multiple locations represent possible locations rather than a route. The strongest location-pair evidence is used. Matching location IDs take priority, supplemented by coordinates, floors, rooms, and detail text. Legacy posts without IDs are compared using coordinates or building text. English color, item-part, floor, and room expressions are also supported.

## Embeddings and run records

With `GEMINI_API_KEY` configured, Gemini `gemini-embedding-001` generates 768-dimensional vectors from post titles, item names, and descriptions, stored in `post_embeddings`. Text changes trigger updates; recommendation queries do not call the model again. If no embedding is available because a key was not configured or generation failed, ranking uses rule scores.

Candidate ranking records the version, filters, component scores, and reasons in `recommendation_runs` and `recommendation_items`. Identical input state reuses an existing `run_id`, but scores are recomputed on every request. Recommendation generation records are distinct from actual user impressions.

## Structure and evaluation

- [router.py](./router.py), [schemas.py](./schemas.py): APIs and response contracts.
- [service.py](./service.py), [repository.py](./repository.py): Candidate queries, ranking, and run persistence.
- [embedding.py](./embedding.py), [model.py](./model.py): Gemini integration and pgvector storage.
- [Evaluation README](../../evaluation/README.md): Fixed datasets, metrics, and reproduction commands.

Local Compose uses PostgreSQL 17 with pgvector. Apply all Alembic migrations to the database. Recommendation accuracy on real user data requires separate labeled evaluation; synthetic results do not establish service-wide accuracy.
