# Posts, locations, and photos

This module creates, searches, and updates lost (`LOST`) and found (`FOUND`) posts and manages their photos and multiple locations. Recommendations, chat, and saved-condition alerts use its posts and search filters.

[Backend documentation](../../README.md)

## API

Paths are relative to `/api/v1`. Write APIs require a Bearer access token. Only the author can edit, complete, delete, or upload photos to a post.

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| `GET` | `/categories` | Public | Category IDs, codes, and names |
| `GET` | `/posts/limits` | Public | Current `max_locations` |
| `GET` | `/posts/location-options` | Public | Campus directory entries, with `locale=ko` or `en` |
| `POST` | `/posts` | Required | Create a manual post, `201` |
| `POST` | `/posts/ai-assisted` | Required | Save a user-reviewed AI draft, `201` |
| `GET` | `/posts` | Public | Search and list posts |
| `GET` | `/posts/mine` | Required | List the user's `OPEN` posts for source selection; `post_type` is required |
| `GET` | `/posts/{post_id}` | Public | Post details |
| `PATCH` | `/posts/{post_id}` | Author | Edit a post |
| `PATCH` | `/posts/{post_id}/status` | Author | Complete with `{"status":"COMPLETED"}` |
| `DELETE` | `/posts/{post_id}` | Author | Soft-delete a post, `204` |
| `POST` | `/posts/{post_id}/images` | Author | Upload one photo, `201` |
| `GET` | `/posts/{post_id}/images` | Public | Photo metadata list |
| `GET` | `/posts/{post_id}/images/{image_id}/content` | Public | Photo bytes |

## Creation and update contracts

Example manual post request. Fetch location IDs from `/posts/location-options` first.

```json
{
  "post_type": "LOST",
  "title": "Lost wireless earbuds at the Student Center",
  "description": "The black case has a green sticker.",
  "item_name": "wireless earbuds",
  "locations": [
    {"location_id": "nsc_student_center", "location_text": "1F"}
  ],
  "event_start_at": "2026-12-18T13:00:00+09:00",
  "event_end_at": "2026-12-18T15:00:00+09:00"
}
```

- `post_type`, `title`, and `description` are required. Titles contain 1–100 characters, and descriptions cannot be empty.
- `item_name` allows up to 100 characters. `category_id` must identify a registered category. The author is determined from the token.
- Manual posts require 1–20 locations with directory-backed `location_id` values. Each optional `location_text` contains up to 255 characters of location detail.
- Send `latitude` and `longitude` together. Latitude ranges from -90 to 90 and longitude from -180 to 180, with up to 6 decimal places.
- Event times are optional. Send `event_start_at` and `event_end_at` together with time zones; the start cannot follow the end.
- New posts are `OPEN`. The creation endpoint sets `creation_method` to `MANUAL` or `AI_ASSISTED`.

Omitted `PATCH` fields remain unchanged. Sending `locations` replaces the entire list; manual posts must retain at least one directory-backed location. Do not combine `locations` with the legacy top-level `location_text` or coordinate fields. AI-assisted posts retain compatibility rules allowing text/coordinate locations and an empty location list.

Responses include the post ID, author ID and nickname, content, locations, event times, status, creation method, and creation/update timestamps. Locations are ordered by `position` and include `display_text` and `display_text_en`. The first location is also reflected in the legacy top-level fields. [AI post drafts](../ai/README.md) covers draft generation and the conversation workflow.

## Search and lists

`GET /posts` accepts `post_type`, `status`, `limit` (default 20, maximum 100), and `offset`. It returns `items`, `total`, `limit`, and `offset`. Public queries exclude soft-deleted posts.

Shared filters are `q`, `category_id`, `title_terms`, `content_terms`, `location_ids`, `location_terms`, `event_start_at`, and `event_end_at`. Repeat the query parameter name for array filters; each array allows up to 20 entries. Fields are combined with AND, and phrases within a field with OR. Location conditions cover every location in a post, and time conditions check interval overlap. The legacy `event_at` is treated as a point interval.

The same filters are used by [candidate ranking](../matching/README.md) and [saved search conditions](../users/README.md).

## Photo storage and cleanup

Upload photos one at a time using the `file` field in `multipart/form-data`. JPEG, PNG, and WebP are supported, with MIME and file-signature validation. Each photo is limited to 5MiB, with up to 5 photos per post. Responses include the photo ID, position, content type, and `content_url`.

Files are stored in a private Supabase bucket and served through the API. Configure `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, and `SUPABASE_STORAGE_BUCKET`. `storage_jobs.py` and `storage_worker.py` clean up files left by failed uploads or account deletion.

## Key files

- [router.py](./router.py), [schemas.py](./schemas.py): APIs and input/output contracts.
- [service.py](./service.py), [repository.py](./repository.py), [model.py](./model.py): Business rules and persistence.
- [filters.py](./filters.py), [location_directory.py](./location_directory.py): Search filters and campus directory access.
- [storage.py](./storage.py), [storage_jobs.py](./storage_jobs.py), [storage_worker.py](./storage_worker.py): Photo storage and cleanup.
