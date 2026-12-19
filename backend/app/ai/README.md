# AI post drafts

This module generates post drafts from lost/found descriptions and photos. Users can request a draft in one call or provide item, location, and event-date information through a conversation. Korean (`ko`) and English (`en`) are supported.

[Backend documentation](../../README.md)

## Directory structure

```text
ai/
├── core/                       # Model calls, prompts, schemas, and image processing
│   ├── concurrency.py          # Text and vision request concurrency limits
│   ├── image_resize.py         # Image validation and resizing
│   ├── prompt.py               # Text-generation prompts
│   ├── providers.py            # OpenAI and Ollama text providers
│   ├── relative_dates.py       # Relative-date parsing and normalization
│   ├── schemas.py              # Internal text-model schemas
│   ├── service.py              # Text generation service
│   ├── vision_prompt.py        # Image-analysis prompt
│   ├── vision_providers.py     # OpenAI and Ollama vision providers
│   ├── vision_schemas.py       # Internal image-analysis schemas
│   └── vision_service.py       # Image-analysis service
├── knowledge/                  # Campus location data and retrieval
│   ├── campus_locations.json   # Canonical locations and Korean/English aliases
│   └── location_retriever.py   # Location search and normalization
├── guardrails.py               # Input safety and topic validation
├── location_options.py         # Location candidate selection options
├── quota.py                    # Daily image quota accounting
├── router.py                   # HTTP endpoints and request coordination
├── schemas.py                  # Public API request and response schemas
├── service.py                  # Draft, category, location, and time integration
└── workflow.py                 # LangGraph conversational drafting workflow
```

## API

The base path is `/api/v1/ai`. All endpoints require a Bearer access token.

| Method | Path | Input format | Response |
|---|---|---|---|
| `POST` | `/post-drafts` | JSON | `AIDraftResponse`: Single-request draft |
| `POST` | `/post-draft-chat` | JSON | `AIChatResponse`: Follow-up question or completed draft |
| `POST` | `/post-draft-chat-with-images` | multipart | `AIChatResponse`: Conversation with photo analysis |

After review, the user publishes the draft through `POST /api/v1/posts/ai-assisted` in the [posts API](../posts/README.md). The AI API does not save posts automatically.

### Single-request drafting

Input to `POST /post-drafts`:

| Field | Format and constraints | Purpose |
|---|---|---|
| `post_type` | `LOST` or `FOUND`, required | Post type |
| `natural_language` | 1–4,000 characters, required | User description |
| `locale` | `ko` or `en`, default `ko` | Question and draft language |
| `selected_location_ids` | Up to 20 unique entries | IDs selected from campus directory candidates |
| `confirmed_location` | `text`, `latitude`, `longitude` | Map-confirmed location; all three fields are required when supplied |
| `confirmed_event_start_at`, `confirmed_event_end_at` | Timestamps with time zones, supplied together | User-confirmed event interval |

Responses include title, description, item name, category, location, and time, plus `category_code`, `location_candidates`, `location_options`, `selected_location_ids`, `time_precision`, `keywords`, `missing_fields`, and `warnings`. Missing information remains in `missing_fields`.

Category codes are mapped to database category IDs. Selected location IDs must belong to candidates found for that request. The event start cannot follow the end; future times are capped at the reference time or treated as missing.

### Conversational requests and state

`POST /post-draft-chat` requires `post_type` and `messages`. Each message is `{"role":"user","content":"..."}`. Requests contain 1–12 messages, with up to 2,000 characters each and 3,600 characters in total.

```json
{
  "post_type": "LOST",
  "locale": "en",
  "messages": [
    {"role": "user", "content": "I lost black wireless earbuds at the NSC Student Center yesterday."}
  ]
}
```

Follow-up requests include accumulated messages and state from the previous response.

| Field | Purpose |
|---|---|
| `required_fields` | Collected item, location, and time information, plus missing fields |
| `pending_field` | Current question: `item_name`, `location`, `location_selection`, or `event_time` |
| `selected_location_ids` | Location candidates selected by the user |
| `location_correction` | Correction text for another location search; cannot accompany a location ID selection |
| `confirmed_location` | Map-confirmed location name and coordinates |
| `image_attributes` | Merged attributes from an earlier photo request |

Responses contain `status`, `assistant_message`, `draft`, `required_fields`, `pending_field`, `collected_fields`, `selected_location_ids`, `images_analyzed`, and `image_attributes`.

- `NEEDS_INPUT`: Answer the question or location selection in `assistant_message`.
- `READY`: Item, location, and event date have been collected, and `draft` is ready for review. Time of day and location details are optional.

Conversation state is not stored on the server. Progress is restored from `required_fields`. The request's `draft` is not used for state restoration, and `collected_fields` is passed through to the response. Normalized multiple locations are provided as location ID/detail pairs in `required_fields.locations`.

### Requests with photos

Multipart fields for `POST /post-draft-chat-with-images`:

- `payload`: A JSON string serialized from the `AIChatRequest` above.
- `images`: JPEG, PNG, or WebP; up to 5 photos, each at most 5MiB.

The API validates MIME types and file signatures and resizes large photos to `AI_IMAGE_MAX_SIDE`. It extracts item names, categories, colors, brands, materials, shapes, visible text, and other attributes, merging results across photos. Photos alone do not determine event locations or times.

Original photos are used in memory during request processing. Pass `image_attributes` to later text requests to reuse the result without resending photos. Validated image attempts are recorded in `event_logs` for the daily quota; consumed attempts remain counted even if the provider call fails.

## Processing flow

The conversation workflow in `workflow.py`:

```text
START → analyze_images → retrieve
                           ├─ No previous fields → extract ─┬─ Missing fields → request → END
                           │                                └─ Complete → draft → END
                           ├─ Previous fields incomplete → collect ─┬─ Missing fields → request → END
                           │                                        └─ Complete → draft → END
                           └─ Previous fields complete → draft → END
```

| Stage | Processing |
|---|---|
| `analyze_images` | Analyze new photos and merge attributes; skip when no photos are supplied |
| `retrieve` | Search the campus directory using the latest answer, correction, or accumulated messages |
| `extract` | Extract the item, event date, optional time, and location details from the initial input |
| `collect` | Apply the current answer and extract additional required information |
| `request` | Generate the next question or location selection prompt |
| `draft` | Generate title, description, category, and keywords from collected fields and photo attributes |

The final conversational draft retains the collected item, location, and time values. Title and description generation receives normalized information and validated photo attributes as `trusted_context` instead of the full original conversation. Conflicts between photo and text evidence, such as item or color differences, produce warnings.

### Locations and times

The [campus directory](./knowledge/campus_locations.json) is searched by canonical names and aliases using NFKC normalization and case-insensitive comparisons. It handles Korean/English aliases, campus hints, and multiple locations. A single candidate is selected automatically; multiple candidates require user selection. Map-confirmed locations are also accepted.

Floors, relative details, and original location phrases are retained in `location_detail`, `location_details`, `location_phrases`, and `locations` for draft content and post location fields. Locations represent possible places rather than a route.

Times use `Asia/Seoul`.

| `time_precision` | Conversion |
|---|---|
| `DATE_ONLY` | Start through end of the given date |
| `EXACT` | Identical start and end time |
| `APPROXIMATE` | 30 minutes before and after the supplied time |
| `RANGE` | Explicit start and end time |

An interval ending today is capped at the current reference time. Missing or ambiguous dates trigger another `event_time` question.

## Configuration and request limits

The AI and LangSmith sections of [backend/.env.example](../../.env.example) describe each variable and where to obtain its value.

| Setting | Purpose |
|---|---|
| `AI_PROVIDER` | Text and vision provider: `openai` or `ollama` |
| `AI_MODEL`, `AI_VISION_MODEL` | Text model and image-capable model |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL` | OpenAI authentication and the base URL for `/responses` |
| `OLLAMA_BASE_URL` | Ollama base URL for `/api/chat` |
| `AI_TIMEOUT_SECONDS`, `AI_REASONING_EFFORT` | Request timeout and OpenAI text reasoning options |
| `AI_*_MAX_OUTPUT_TOKENS` | Output limits for drafts, field extraction, and vision analysis |
| `AI_TEXT_MAX_CONCURRENCY`, `AI_VISION_MAX_CONCURRENCY` | Concurrent provider calls per process |
| `AI_SLOT_WAIT_SECONDS`, `AI_VISION_MAX_WAITERS` | Provider slot wait timeout and vision queue capacity |
| `AI_DAILY_IMAGE_LIMIT`, `AI_IMAGE_MAX_SIDE` | Per-user daily image-attempt quota and analysis image size |
| `AI_BUSY_RETRY_AFTER_SECONDS` | `Retry-After` value for busy responses |
| `LANGSMITH_*` | Optional LangGraph tracing |

Use model IDs available from the selected provider. The OpenAI text model must support the JSON schema and reasoning options sent by the code; the vision model must support image input and JSON schema. Install Ollama models locally first and use a server address reachable from the container.

Each user may have one active AI request at a time. This lock and the concurrent-call limits apply within an API process. Daily image usage is counted in the database by KST date. The example quota is 20 images per day and can be changed through environment variables. Enabling tracing may send inputs, outputs, and workflow state to LangSmith.

## Error responses

| Status | Condition |
|---|---|
| `401` | Authentication failure |
| `422` | Invalid input, location selection, or photos; requests rejected by URL, instruction, or topic checks |
| `429` | Another active request for the same user, full provider slots/queue, provider rate limit, or daily image quota |
| `503` | Provider configuration, request, or response failure; missing database category |

Busy and provider rate-limit responses include a retry interval. Application errors use the backend's shared `error.code` and `error.message` format.

## Code and validation

- [router.py](./router.py), [schemas.py](./schemas.py): APIs, authentication, and public input/output contracts.
- [service.py](./service.py), [workflow.py](./workflow.py): Category, location, and time integration and conversation flow.
- [guardrails.py](./guardrails.py), [quota.py](./quota.py): Input checks and daily image usage accounting.
- [core/](./core/): Text/vision prompts, providers, schemas, image processing, and concurrent-call limits.
- [knowledge/](./knowledge/), [location_options.py](./location_options.py): Campus directory search and location selection options.

Initial setup: [backend configuration](../../README.md#configuration-and-execution). Run these checks from the repository root.

```powershell
docker compose run --rm backend python -m pytest -q tests/test_ai_guardrails.py tests/test_ai_location_normalization.py tests/test_ai_relative_dates.py tests/test_ai_time_normalization.py
```
