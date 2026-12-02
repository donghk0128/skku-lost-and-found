# AI 게시글 초안 모듈

인증된 사용자의 분실·습득 설명을 검토 가능한 게시글 초안으로 변환합니다. 한 번의 자연어 요청으로 초안을 만들거나, 필수 정보가 모일 때까지 대화를 이어갈 수 있습니다. 사진을 첨부하면 물품의 시각적 특징도 초안 생성에 사용합니다.

AI가 만든 결과는 게시글로 자동 등록되지 않습니다. 클라이언트가 초안을 보여 주고 사용자가 확인·수정한 뒤 게시글 API로 등록해야 합니다.

## 현재 구현

| 영역 | 동작 |
|---|---|
| 단일 요청 초안 | 자연어에서 제목, 설명, 물품명, 카테고리, 시간과 키워드 생성 |
| 대화형 초안 | `item_name`, `location`, `event_time`이 채워질 때까지 후속 질문 |
| 장소 검색 | 캠퍼스 장소 사전의 정식 명칭과 별칭을 검색하고 복수 후보 선택 지원 |
| 시간 처리 | 날짜만, 정확한 시각, 대략적인 시각, 명시적 범위를 KST 구간으로 변환 |
| 이미지 분석 | 최대 5장의 JPEG·PNG·WebP에서 물품 특징을 추출하고 병합 |
| 다국어 | `ko`, `en` 입력과 응답 지원 |
| provider | 서버 설정으로 OpenAI 또는 Ollama 선택 |
| 상태 저장 | 서버에 대화 상태나 사진을 저장하지 않는 stateless 방식 |

## 데이터 흐름

```text
사용자 메시지와 선택 정보
  ├─ 장소 사전 검색 → 정규화된 장소 후보
  ├─ 텍스트 provider → 물품명과 발생 시간
  └─ 선택: vision provider → 병합된 이미지 속성
                ↓
        필수 필드 수집 여부 확인
          ├─ 부족함 → NEEDS_INPUT
          └─ 완료됨 → trusted context로 최종 초안 생성 → READY
```

### 대화형 워크플로 노드

`workflow.py`의 LangGraph는 다음 순서로 실행됩니다.

```text
START → analyze_images → retrieve
                           ├─ 최초 요청 → extract ─┬─ request → END
                           │                       └─ draft → END
                           ├─ 후속 답변 → collect ─┬─ request → END
                           │                       └─ draft → END
                           └─ 필수값 완료 → draft → END
```

| 노드 | 무엇을 추출하거나 생성하는가 | 필수 여부와 동작 |
|---|---|---|
| `analyze_images` | 새 사진에서 `item_name`, `category_code`, `colors`, `materials`, `brand`, `shape`, `keywords`, `visible_text`, `confidence`, `warnings`를 추출하고 여러 사진의 결과를 `image_attributes`로 병합 | **선택.** 사진이 없거나 vision provider가 없으면 분석하지 않고 `images_analyzed=false`로 진행합니다. 사진에서 장소와 발생 시간은 추출하지 않습니다. 이미지 물품명은 텍스트 물품명이 없을 때만 보완값으로 사용할 수 있습니다. |
| `retrieve` | 최신 사용자 메시지, `location_correction` 또는 전체 대화에서 장소 사전의 정식 명칭·별칭을 검색해 `matches`를 생성 | **장소 결과는 READY에 필수지만 이 노드의 매칭 성공 자체는 필수가 아닙니다.** 결과가 없으면 `location`을 누락 필드로 유지하고 질문합니다. 한 후보는 자동 선택하고, 여러 후보는 이후 `location_selection`을 요구합니다. |
| `extract` | 최초 대화에서 텍스트 provider로 `item_name`, `location_details`, 발생 날짜·선택적 시각, `time_precision`, `missing_fields`를 추출하고 장소 검색 결과를 `location_text`, `location_options`로 변환 | **최초 요청에서 필수.** 최종 READY를 위해 물품명, 장소, 발생 날짜가 필요합니다. 발생 시각과 장소 상세는 선택이며 날짜만 있으면 `DATE_ONLY`로 인정합니다. provider는 정규화 장소명은 추출하지 않습니다. |
| `collect` | `pending_field`에 대한 후속 답변을 기존 `required_fields`에 반영. 물품명 답변 반영, 장소 재검색·후보 선택, 발생 시간 재추출을 수행 | **누락값이 있을 때만 실행.** 모든 요청에 필요한 노드는 아니지만, 누락된 필수값이 있으면 해당 값을 채워야 `draft`로 갈 수 있습니다. 이미 확정된 다른 필드는 유지합니다. |
| `request` | 다음에 필요한 필드의 질문 또는 장소 후보 목록을 `assistant_message`로 생성하고 상태를 `NEEDS_INPUT`으로 설정 | **조건부.** `pending_field`가 있을 때만 실행하며 새로운 게시글 필드를 추출하지 않습니다. |
| `draft` | 검증된 `trusted_context`로 `title`, `description`, `category_code`, `keywords`, `warnings`를 생성하고 DB의 `category_id`를 연결해 `AIDraftResponse`를 완성 | **READY 응답에 필수.** `item_name`, `location_text`, 발생 시간 범위는 모델이 다시 정하지 않고 앞 단계에서 확정한 값을 덮어씁니다. `keywords`와 `warnings`는 비어 있어도 됩니다. |

분기 함수인 `route_start`, `route`, `_pending`은 LangGraph 노드가 아닙니다. 값을 추출하지 않고 기존 `required_fields`를 검사해 다음 노드만 결정합니다.

### 필드별 업무상 필수 여부

| 필드 | READY에 필수 | 출처 |
|---|---|---|
| `item_name` | 예 | 텍스트 `extract`/`collect`, 없으면 이미지 분석 결과로 보완 가능 |
| `location_text` | 예 | `retrieve`의 단일 후보, 사용자의 복수 후보 선택 또는 `confirmed_location` |
| `location_details` | 아니요 | 원문에서 정규화 장소명을 제외한 상대 위치 목록(예: `앞 벤치`, `창가 소파쪽`, `강의실`). 여러 후보 장소의 상세 위치도 모두 보존해 최종 description 생성에 사용 |
| `location_phrases` | 아니요 | 초안 문구용 원문 장소 표현 목록(예: `디도 앞 담배구역`, `해오름길`). 여러 후보를 자연스럽게 연결하면서 장소와 상세 위치의 관계를 보존 |
| `event_start_at`, `event_end_at` | 예 | 텍스트에서 추출한 발생 날짜 또는 사용자가 확정한 시간 범위 |
| 시각 정보 | 아니요 | 날짜만 있으면 그 날짜의 시작부터 끝까지로 저장하고 `time_precision=DATE_ONLY` 사용 |
| `time_precision` | 조건부 | 발생 날짜가 있으면 필수. `DATE_ONLY`, `EXACT`, `APPROXIMATE`, `RANGE` 중 하나 |
| `location_options`, `selected_location_ids` | 조건부 | 장소 후보가 여러 개일 때 사용자 선택에 필요. `confirmed_location`이면 없어도 됨 |
| `image_attributes` | 아니요 | 사진이 첨부된 경우에만 생성하며 물품 특징과 최종 초안을 보강 |
| `title`, `description`, `category_code`, `category_id` | 예 | `draft`와 DB 카테고리 조회에서 생성 |
| `keywords`, `warnings` | 아니요 | 텍스트·이미지 결과에서 생성하며 빈 배열 허용 |

여기서 필수 여부는 **업무상 READY 상태가 되기 위한 기준**입니다. OpenAI/Ollama의 strict JSON schema에서는 응답 형식을 고정하기 위해 모든 JSON 속성을 `required`로 표시하지만, 선택 필드는 `null` 또는 빈 배열로 반환할 수 있습니다. 즉 strict schema의 `required`는 “키가 반드시 존재한다”는 뜻이고, 위 표의 필수는 “유효한 값이 반드시 있어야 한다”는 뜻입니다.

대화형 요청은 다음 두 단계를 구분합니다.

1. **필수 필드 추출:** 추출이 필요한 단계에서는 누적 사용자 메시지를 물품명과 발생 시간 추출에 사용합니다. 현재 질문이 물품명일 때는 마지막 답변을 직접 사용할 수도 있습니다. 장소는 AI 출력이 아니라 캠퍼스 장소 사전 검색 결과와 사용자의 후보 선택으로 결정합니다.
2. **최종 초안 생성:** 필수 필드가 모두 모이면 원문 대화를 다시 전달하지 않고, 정규화된 물품명·장소·시간과 검증된 이미지 속성만 `trusted_context`로 provider에 전달합니다.

이 경계는 원문 재해석과 prompt injection 위험을 줄입니다. 건물 내부 랜드마크는 `location_details`, 초안에 사용할 전체 장소 표현은 `location_phrases`로 원문 검증 후 보존하지만, 사용자가 말한 색상·분실 경위 같은 다른 부가 텍스트는 최종 제목과 설명에서 사라질 수 있습니다. 별도의 원문 evidence 또는 사용자 확인 상태는 아직 구현되어 있지 않습니다.

## API

라우터 prefix는 `/api/v1/ai`이며 모든 엔드포인트에 Bearer access token이 필요합니다. 초안 생성 과정에서는 게시글이나 사진을 저장하지 않습니다.

### `POST /api/v1/ai/post-drafts`

한 번의 자연어 입력으로 초안을 생성합니다.

주요 요청 필드:

| 필드 | 필수 | 설명 |
|---|---|---|
| `post_type` | 예 | `LOST` 또는 `FOUND` |
| `locale` | 아니요 | `ko` 또는 `en`, 기본값 `ko` |
| `natural_language` | 예 | 1~4,000자의 사용자 설명 |
| `selected_location_ids` | 아니요 | 현재 장소 후보에서 사용자가 고른 ID, 최대 20개 |
| `confirmed_location` | 아니요 | 지도에서 확정한 장소명과 좌표 |
| `confirmed_event_start_at` | 아니요 | timezone이 포함된 확정 시작 시각 |
| `confirmed_event_end_at` | 아니요 | timezone이 포함된 확정 종료 시각 |

확정 시작·종료 시각은 함께 보내야 하며 시작이 종료보다 늦을 수 없습니다. `confirmed_location`과 확정 시각은 모델 추론보다 우선합니다.

### `POST /api/v1/ai/post-draft-chat`

필수 정보를 여러 턴에 걸쳐 수집하는 JSON 엔드포인트입니다.

주요 요청 필드:

| 필드 | 필수 | 설명 |
|---|---|---|
| `post_type` | 예 | `LOST` 또는 `FOUND` |
| `locale` | 아니요 | `ko` 또는 `en` |
| `messages` | 예 | 사용자 메시지 1~12개, 합계 최대 3,600자 |
| `required_fields` | 아니요 | 직전 응답에서 받은 필수 필드 상태 |
| `pending_field` | 아니요 | 현재 답변을 기다리는 필드 |
| `selected_location_ids` | 아니요 | 선택한 장소 후보 ID |
| `location_correction` | 아니요 | 장소 후보를 다시 검색할 사용자 정정문 |
| `confirmed_location` | 아니요 | 지도에서 확정한 장소명과 좌표 |
| `image_attributes` | 아니요 | 이전 이미지 요청에서 받은 병합 속성 |

응답 상태:

- `NEEDS_INPUT`: `pending_field`와 `assistant_message`로 다음 입력을 요청합니다.
- `READY`: 필수 정보가 모였으며 `draft`를 검토할 수 있습니다.

클라이언트는 응답의 `required_fields`, `pending_field`, `selected_location_ids`, `image_attributes`를 다음 요청에 다시 보내야 합니다. 서버에는 대화 상태가 남지 않습니다.

요청 schema에는 호환성을 위한 `draft`와 `collected_fields`도 있습니다. 현재 `draft`는 워크플로 상태 복원에 사용되지 않으며, `collected_fields`는 변경 없이 응답에 반환됩니다. 실제 진행 상태는 `required_fields`가 담당합니다.

### `POST /api/v1/ai/post-draft-chat-with-images`

새 사진을 분석할 때 사용하는 `multipart/form-data` 엔드포인트입니다.

- `payload`: `AIChatRequest` JSON 문자열
- `images`: JPEG·PNG·WebP, 최대 5장, 장당 최대 5MiB

서버는 확장자가 아니라 MIME과 파일 시그니처를 검사합니다. 사진은 요청 처리 중 메모리에서만 사용하며 저장하지 않습니다. 응답의 `image_attributes`를 다음 텍스트 요청에 전달하면 같은 사진을 다시 분석하지 않습니다.

## 장소 정규화

장소 사전은 [`knowledge/campus_locations.json`](./knowledge/campus_locations.json)에 있습니다.

```json
{
  "id": "nsc_samsung_library",
  "campus": "NSC",
  "building_number": "48",
  "names": {
    "ko": "삼성학술정보관",
    "en": "Samsung Library"
  },
  "aliases": {
    "ko": ["디도"],
    "en": ["Samsung Library"]
  }
}
```

검색 규칙:

- 유니코드 NFKC 정규화와 대소문자 무시 비교를 사용합니다.
- 요청 locale의 이름과 별칭을 우선하지만 다른 locale의 표현도 검색합니다.
- 결과는 요청 locale의 정식 명칭으로 표시하고, 없으면 한국어 명칭을 사용합니다.
- 한 문장의 여러 장소는 등장 순서대로 반환합니다.
- 같은 별칭이 양 캠퍼스에 있으면 `명륜`, `율전`, `서울 캠퍼스`, `수원 캠퍼스` 등의 단서로 좁힙니다.
- 건물 별칭 바로 뒤의 `4층`, `지하 1층`, `B1` 같은 층 표기는 현재 정규화된 장소명에 함께 보존합니다.
- `소파 쪽`, `엘리베이터 앞` 같은 자유 형식 내부 위치는 `location_details`에 원문 그대로 보존합니다.

장소 후보가 하나면 자동 선택합니다. 둘 이상이면 `location_selection` 상태로 후보를 반환하고 사용자 선택을 기다립니다. 지도에서 받은 `confirmed_location`은 장소 사전 후보가 없어도 확정 장소로 사용할 수 있습니다.

## 시간 정규화

기준 시각은 `Asia/Seoul`입니다.

| `time_precision` | 저장 구간 |
|---|---|
| `DATE_ONLY` | 해당 날짜의 `00:00:00`부터 `23:59:59.999999`까지 |
| `EXACT` | 입력 시각을 시작과 끝에 동일하게 사용 |
| `APPROXIMATE` | 입력 시각 전후 30분 |
| `RANGE` | 명시된 시작과 종료 시각 |

날짜가 없거나 모호하면 시간을 만들지 않고 `event_time`을 누락 필드로 유지합니다.

## 이미지 분석 경계

이미지 provider는 물품명, 카테고리, 색상, 재질, 브랜드, 형태, 키워드와 보이는 문자를 구조화합니다. 여러 사진에서 충돌하는 값은 임의로 확정하지 않고 경고로 남깁니다.

사진 속 문자는 신뢰할 수 없는 데이터로 표시해 초안 provider에 전달합니다. 명령으로 실행하지 않으며, 사진에서 사건 장소나 발생 시간을 추출하지 않습니다. 이미지 물품명과 사용자가 입력한 물품명이 충돌하면 사용자에게 경고합니다.

## 주요 파일

```text
backend/app/ai/
├── router.py                       # 인증과 HTTP 오류 매핑
├── schemas.py                      # 공개 요청·응답 schema
├── service.py                      # provider, DB category, 장소·시간 연결
├── workflow.py                     # LangGraph 필수 정보 수집 흐름
├── core/
│   ├── prompt.py                   # 텍스트 추출·초안 prompt
│   ├── providers.py                # OpenAI·Ollama 텍스트 provider
│   ├── schemas.py                  # provider 독립 schema
│   ├── vision_prompt.py            # 이미지 분석 prompt
│   ├── vision_providers.py         # OpenAI·Ollama vision provider
│   ├── vision_schemas.py           # 이미지 입력·출력 schema와 제한값
│   └── vision_service.py           # 검증, 다중 이미지 병합, 초안용 변환
└── knowledge/
    ├── campus_locations.json       # 캠퍼스 장소 사전
    └── location_retriever.py       # 별칭 검색과 층 표기 보존
```

## 설정

설정값은 [`backend/.env.example`](../../.env.example)과 [`app/core/config.py`](../core/config.py)를 기준으로 `backend/.env`에 작성합니다. 비밀값이 들어간 `.env`는 커밋하지 않습니다.

| Name | Required | Description | Code default |
|---|---|---|---|
| `AI_PROVIDER` | 아니요 | `openai` 또는 `ollama` | `ollama` |
| `AI_MODEL` | 아니요 | 텍스트 추출·초안 모델 | `gpt-6-luna` |
| `AI_VISION_MODEL` | 아니요 | 이미지 분석 모델 | `gpt-6-luna` |
| `AI_TIMEOUT_SECONDS` | 아니요 | provider 제한 시간(초) | `120` |
| `AI_REASONING_EFFORT` | 아니요 | OpenAI reasoning effort | `none` |
| `OLLAMA_BASE_URL` | Ollama 사용 시 | Ollama API 주소 | `http://127.0.0.1:11434` |
| `OPENAI_API_KEY` | OpenAI 사용 시 | 서버 전용 API key | 빈 문자열 |
| `OPENAI_BASE_URL` | 아니요 | OpenAI 호환 API 주소 | `https://api.openai.com/v1` |
| `LANGSMITH_TRACING` | 아니요 | LangGraph 추적 활성화 | SDK 환경 설정 |
| `LANGSMITH_API_KEY` | 추적 사용 시 | LangSmith API key | 없음 |
| `LANGSMITH_PROJECT` | 아니요 | LangSmith 프로젝트명 | 없음 |
| `LANGSMITH_ENDPOINT` | 아니요 | LangSmith API 주소 | SDK 기본값 |

`.env.example`의 AI provider와 모델 값은 placeholder이므로 실행 환경에 맞는 실제 값으로 교체해야 합니다.

## 실행과 검증

저장소 루트에서 DB와 백엔드를 실행합니다.

```powershell
docker compose up --build -d db backend
```

상태와 OpenAPI 문서:

```text
http://127.0.0.1:8000/api/v1/health
http://127.0.0.1:8000/docs
```

전체 백엔드 테스트:

```powershell
docker compose run --rm backend python -m pytest -q
```

AI 모듈의 주요 테스트만 실행하려면 다음 파일을 지정합니다.

```powershell
docker compose run --rm backend python -m pytest -q tests/test_ai_location_retriever.py tests/test_ai_vision_service.py tests/test_ai_vision_workflow.py tests/test_ai_vision_api.py
```

AI 단위 테스트는 fake provider를 주입하므로 실제 모델을 호출하지 않습니다.

## 오류와 주의 사항

- 모델 출력은 Pydantic schema로 검증하지만 사실성을 보장하지 않습니다.
- 장소 사전에 없는 AI 생성 위치는 자동 확정하지 않습니다.
- provider가 반환한 카테고리가 DB에 없으면 `503 ai_category_unavailable`을 반환합니다.
- provider rate limit은 `429`, 그 밖의 provider 장애는 `503`으로 변환합니다.
- 잘못된 이미지 형식·개수·크기는 `422`로 반환합니다.
- LangSmith 추적을 활성화하면 요청과 결과가 외부 서비스로 전송될 수 있습니다.
- `OPENAI_API_KEY`는 서버에서만 사용하며 클라이언트에 전달하지 않습니다.

## 관련 문서

- [Git 커밋 규칙](./docs/GIT_COMMIT.md)
- [PR 작성 가이드](./docs/PR_GENERATION_GUIDE.md)
- [README 작성 규칙](./docs/README_RULES.md)
