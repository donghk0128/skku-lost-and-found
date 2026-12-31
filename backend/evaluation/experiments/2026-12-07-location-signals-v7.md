# 매칭 v7: 사전 장소 ID·좌표·층수·추가 설명

- **작성:** 2026-12-07 KST
- **기준:** 최신 `develop`의 `hybrid-v6`
- **최초 평가 시점 상태:** 구현·오프라인 비교 완료. 당시 배포·공용 DB 변경 없음.
- **후속 상태 (2026-12-31 정리):** 아래 서버 시험 배포를 거쳐 [PR #74](https://github.com/donghk0128/skku-lost-and-found/pull/74)가 2026-12-07 KST `develop`에 병합됐다. [PR #78](https://github.com/donghk0128/skku-lost-and-found/pull/78)에서 영어 표현 지원을 추가한 `hybrid-v8`로 발전했고, [PR #90](https://github.com/donghk0128/skku-lost-and-found/pull/90)으로 최종 통합됐다. 이 문서의 수치는 당시 v7 실험 기록이며 v8 지표가 아니다.

## 가설과 규칙

일반 게시글은 사전 장소 ID를 필수로 저장하지만 좌표와 추가 설명은 없을 수 있다. v6은
이런 글 사이에서 같은 건물을 위치 신호로 쓰지 못한다. 같은 ID를 우선하고, 가까운
좌표는 보조로, 명시된 같은 층과 구체적인 추가 설명은 작은 보너스로 쓴다. 기존 위치
가중치 0.30과 시간·텍스트·카테고리·색상 처리는 유지한다.

각 장소 쌍을 독립적으로 계산한다. 양쪽 ID가 같으면 기본 점수 0.78, 좌표가 있으면
거리 0에서 최대 0.12를 더한다. 다른 ID는 좌표가 가까워도 최대 0.65다.
한쪽 ID가 없으면 기존 좌표 점수를 유지하고, 좌표도 없으면 건물 텍스트 일치의
최대 0.65를 쓴다. 같은 층은 0.07을 더하고 다른 층은 감점하지 않는다. 같은 호실
표현은 0.05, 그 외 완전히 같은 부가 표현은 0.03을 더한다. 합계 상한은 1.0이다.
ID가 양쪽 모두 없으면 v6의 좌표 우선·텍스트 대체 규칙을 그대로 사용한다.

## 로컬 비교

`python -m scripts.evaluate_location_signals_offline`은 DB·Gemini 호출 없이
손으로 구성한 7개 사례를 실행한다. 각 사례는 기준 글 1개, 정답 후보 1개,
혼동 후보 1개이며 임베딩 점수는 모두 0.8로 고정한다. 따라서 이 결과는
장소 점수의 예상 동작을 분리해 보는 **행동 사례 검사**다. 실제 추천 정확도나
임베딩과의 상호작용을 추정하는 표본이 아니다.

| 사례 | v6 정답 순위 | v7 정답 순위 |
|---|---:|---:|
| ID만 같은 글 | 2 | 1 |
| 같은 건물·같은 층 | 2 | 1 |
| 같은 ID의 핀 vs 다른 ID의 가까운 핀 | 2 | 1 |
| 다른 ID끼리 가까운 핀 | 1 | 1 |
| ID 없는 기존 핀 | 1 | 1 |
| 두 번째 가능한 장소에서 ID 일치 | 2 | 1 |
| 다른 ID의 가까운 핀이 실제 정답 | 1 | 2 |

이 7개에서는 Recall@1이 3/7 → 6/7, MRR이 0.7143 → 0.9286이다.
사례가 새 규칙의 가설을 겨냥해 구성됐고 후보가 둘뿐이므로 이 숫자를
성능 개선의 일반적 증거로 사용하지 않는다. 마지막 반례는 같은 ID의 핀이
멀리 찍혔어도 ID를 감점하지 않는 정책이 실제 정답을 밀어낼 수 있음을 보인다.
세부 장소의 표현이 달라질 때 별칭을 얼마나 허용할지도 아직 검증되지 않았다.

기존 12쌍·8쌍·16쌍 평가 데이터는 새 `location_id`가 없는 이전 형식이므로
v7 위치 로직의 효과를 측정하지 못한다. 과거 v4/v5 지표는 EC2 일회성
컨테이너와 개발 PostgreSQL의 저장된 임베딩으로 계산했다. 아래에는 장소
ID·층수·부가 설명을 포함한 새 고정 정답표로 규칙 점수와 실제 Gemini
임베딩을 포함한 혼합 점수를 각각 비교했다. 같은 데이터·임베딩·
코드라면 로컬과 서버의 순위 계산은 같아야 하며, 서버 실행 자체가 정확도
증거를 추가하지는 않는다. 서버에서는 배포 환경의 DB·API 연동을 별도로 확인한다.

## 80쌍 고정 평가셋과 판단 과정

7개 행동 사례는 규칙의 예상 동작을 확인했지만 성능 판단에는 너무 작고
가설에 맞춰 작성됐다. 그래서 기존 자료는 그대로 두고 새 합성 게시글
80쌍을 만들었다. 조정용 50쌍과 확인용 30쌍은 서로 겹치지 않는다. 각
질의는 같은 분할의 반대 유형 모든 글을 후보로 사용한다. 물건 종류별로
4개의 비슷한 외형·내용물을 넣어 혼동 후보를 만들고, 10가지 장소·시간
상황을 두 분할 모두에 포함했다. 파일 해시와 재현 명령은 아래에 고정했다.

첫 데이터 생성에서는 제1·제2공학관의 장소 ID 철자를 실제 사전과 다르게
적었다. 평가 실행 전에 사전 ID 검증을 생성기에 추가하고 ID를 고쳐 파일을
동결했다. **동결 해시는 수정된 파일의 해시**다.

첫 조정용 규칙 점수 비교에서는 v6 정답 1위가 62/100, v7이 77/100이었다.
하지만 v7의 Recall@5가 1.00에서 0.99로 떨어졌고, 한쪽에만 장소 ID가
있는 사례가 주로 악화됐다. 원인은 ID가 없는 기존 글의 좌표 일치 점수를
0.80으로 임의 제한한 것이었다. 팀에서 합의한 기존 글 호환 정책에도 맞지
않아, **한쪽 ID가 없으면 기존 좌표 점수를 유지**하도록 고쳤다. 같은 데이터
해시로 조정용을 다시 평가했고 v7의 Recall@1은 82/100, Recall@5는
1.00, MRR은 0.8975였다.

이 수정 이후 점수 규칙을 고정하고 확인용 30쌍을 한 번 실행했다.

| 분할·모드 | v6 Recall@1 | v7 Recall@1 | v6 Recall@5 | v7 Recall@5 | v6 MRR | v7 MRR |
|---|---:|---:|---:|---:|---:|---:|
| 조정용 50쌍·규칙만, 100질의 | 0.62 | 0.82 | 1.00 | 1.00 | 0.8008 | 0.8975 |
| 확인용 30쌍·규칙만, 60질의 | 0.70 | 0.75 | 1.00 | 1.00 | 0.8472 | 0.8639 |

확인용에서는 정답 순위가 좋아진 질의 10개, 나빠진 질의 9개였다.
특히 다른 장소 ID의 가까운 핀이 정답인 경우와, 습득이 분실보다 먼저인
경우에 악화가 보였다. 확인용 정답 1위의 순증은 **3/60질의**다. 두 방향은
같은 30개 물건 쌍에서 나오며, 물건과 글도 모두 합성이다. 따라서
"실제 서비스에서 정확도가 개선됐다"는 결론은 내리지 않는다. 다른 ID의
가까운 핀보다 같은 ID를 우선하는 정책의 이점과 비용을 드러낸 결과로 본다.
확인용 결과를 보고 이 v1 점수를 다시 조정하지 않는다.

규칙 점수 평가는 로컬 Docker에서 DB·네트워크 없이 했다. 위 수치와
판단 과정은 이 문서에 남겼으며, 필요하면 아래 명령에서 `--embeddings`를
빼고 `--output`을 별도 규칙 결과 파일로 바꿔 다시 계산할 수 있다.

## Gemini 임베딩을 포함한 전체 점수

사용자가 로컬 키 설정을 선택한 뒤, 2026-12-07에 합성 게시글 160개의
Gemini `gemini-embedding-001` 768차원 벡터를 생성했다. 생성 단계만
Gemini API를 호출했고 공용 DB·서버는 사용하지 않았다. 두 스냅샷은
데이터 SHA-256과 각 게시글의 임베딩 입력 본문 SHA-256을 기록한다.
v6와 v7은 **동일한 벡터**를 사용하며 운영 코드와 같은 규칙·의미
가중치 0.5/0.5와 색상 충돌 감점 0.25를 사용했다. 평가 실행 자체는
네트워크와 DB 없이 진행했다.

| 분할·모드 | v6 Recall@1 | v7 Recall@1 | v6 Recall@5 | v7 Recall@5 | v6 MRR | v7 MRR |
|---|---:|---:|---:|---:|---:|---:|
| 조정용 50쌍·Gemini 혼합, 100질의 | 0.97 | 0.96 | 1.00 | 1.00 | 0.985 | 0.975 |
| 확인용 30쌍·Gemini 혼합, 60질의 | 0.9667 | 1.00 | 1.00 | 1.00 | 0.9833 | 1.00 |

방향별로 조정용 분실→습득은 0.98→0.92, 습득→분실은 0.96→1.00이다.
확인용 분실→습득은 0.9333→1.00, 습득→분실은 두 버전 모두 1.00이다.
조정용 순위 변화 7건 중 3건은 개선, 4건은 악화했다. 악화 4건은 모두
`near_other_id`로, 실제 정답의 장소 ID가 다르지만 좌표가 가까운
사례다. 확인용 순위 변화 2건은 모두 `room` 사례의 개선이다.

규칙만 비교하면 조정용에서 20/100질의 개선이 보이지만, 실제 임베딩을
섞으면 기준 v6이 이미 97/100질의를 맞혀 여지가 작다. v7은 조정용에서
정답 1위가 1건 줄고 확인용에서 2건 늘었다. 그러므로 이 평가만으로
v7이 전체 매칭 성능을 안정적으로 높였다고 결론 내릴 수 없다.
확인용 결과는 이미 열어 보았으므로 그 결과에 맞춘 추가 가중치 조정에는
새 확인용 데이터가 필요하다. 합성 글의 문구가 반복되어 의미 임베딩이
실제 게시글보다 문제를 쉽게 풀었을 가능성도 있다.

`location_v7_{dev,holdout}_hybrid_result.json`에는 방향별 지표와 순위
변화 코드가 있다. 벡터 스냅샷도 고정해 다른 로컬 작업 환경에서 키나
Gemini 호출 없이 같은 비교를 반복할 수 있다. 실제 반환 쌍의 매칭 정확도는
**아직 미검증**이다. 배포 API 동작은 아래 시험 배포 기록의 범위에서 확인했다.

## 고정 입력과 재실행

게시글과 좌표는 모두 가상 데이터다. 좌표는 건물 실측 위치가 아닌 통제된
시험점이고, 같은 코드의 분실·습득 글이 동일 물건이라는 작성 기준을
정답으로 삼았다. 양방향 두 질의는 한 물건 쌍에서 나와 독립 표본이 아니다.
개발용과 확인용은 글이 겹치지 않지만 같은 템플릿을 사용하므로, 이 결과를
실제 서비스 정확도로 해석하지 않는다.

| 파일 | 정답 쌍·글 수 | SHA-256 |
|---|---:|---|
| `benchmark_location_v7_dev_v1.json` | 50쌍·100글 | `8722b1a2388faa668002f3dea8fa9a9950d65a1b3ec7e475d8e53d03c9c3d1d9` |
| `benchmark_location_v7_holdout_v1.json` | 30쌍·60글 | `ba93bbc6bca3e3e4a3fb05d7f98df2ef899e6f7b5c9e95dbfb86cad41bc72af3` |
| `location_v7_dev_embeddings.json` | 100글 | `253b4f5a2ef6cd4e8a07d9b488defc6e27ee965839c9a9e6b70f052c0833efa0` |
| `location_v7_holdout_embeddings.json` | 60글 | `b869b5fd1077c772a891e8362da154e7dafedd3b1dda046d9e6aec18c1eff653` |

정확한 v7 재실행에는 당시 PR #74의 최종 head 커밋
`294862b4d23622c5fd31b6c789e94fa3e0bf3764`를 사용한다. 최신 main의 채점
코드는 v8이므로 v7 결과로 해석하면 안 된다. 기존 작업 디렉터리를 변경하지
않도록 별도 worktree에서 아래 명령을 실행한다. `build_location_benchmark_v1`은 장소 ID와 파일 내용을 검증하고
기존 고정 파일을 덮어쓰지 않는다. 새 평가셋은 기존 v1을 고치지 말고
별도 버전으로 만든다. 평가 컨테이너는 네트워크와 DB 없이 실행된다.
벡터 스냅샷에는 모델·데이터·게시글 본문 해시와 768차원 벡터만 있으며
API 키는 없다. 따라서 재실행에 Gemini 키나 호출이 필요하지 않다.

```powershell
# Run from your current repository root; use an unused directory name.
git fetch origin
git worktree add --detach ../skku-v7-eval 294862b4d23622c5fd31b6c789e94fa3e0bf3764
Set-Location ../skku-v7-eval
docker build -t skku-location-eval:local backend
docker run --rm --network none skku-location-eval:local python -m scripts.build_location_benchmark_v1
docker run --rm --network none -v "${PWD}/backend/evaluation:/app/evaluation" -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=test-secret-key-that-is-long-enough skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_dev_v1.json --embeddings evaluation/location_v7_dev_embeddings.json --output evaluation/location_v7_dev_replay.json
docker run --rm --network none -v "${PWD}/backend/evaluation:/app/evaluation" -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=test-secret-key-that-is-long-enough skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_holdout_v1.json --embeddings evaluation/location_v7_holdout_embeddings.json --output evaluation/location_v7_holdout_replay.json
```

스냅샷을 새로 생성할 때만 `backend/.env`의 `GEMINI_API_KEY`가 필요하다.
`scripts.create_location_embedding_snapshot`은 중단 후 재실행할 수 있다.
`.env`는 Git과 Docker 빌드에서 제외한다. 평가 결과를 다시 만들 때는
데이터·벡터 해시와 `embedding_mode`를 함께 확인한다. 확인용 30쌍은
v7 초안을 고정한 뒤 이미 평가했으므로 이 결과에 맞춰 점수를 조정하지 않는다.

## PR·배포 인수인계

2026-12-07 로컬 점검에서 백엔드 테스트 301개가 통과하고 14개가
건너뛰었다. 일회용 PostgreSQL에서 pgvector 통합 테스트 1개와
`alembic upgrade head`의 `0024_post_location_ids`까지의 적용이 통과했다.
저장된 장소 ID가 API 순위와 추천 기록에 반영되는 회귀 테스트도 포함했다.
일회용 DB는 정리했다. 실제 서비스 DB의 데이터 보존과 배포 API는 이 시점에
아직 확인하지 않았다.

이 브랜치는 Alembic 파일을 추가하지 않는다. 최신 `develop`의 head는
`0024_post_location_ids`다. 서버는 이전에 `0020_storage_cleanup_jobs`와
`feat/supabase-image-storage` 브랜치로 보고됐으므로 배포 직전에 다시
확인한다. 그대로라면 최신 코드 전환과 `0021`~`0024` 적용을 팀의
배포 절차로 진행한다. PR에는 위 혼합 점수의 악화 사례와 합성 데이터의
한계를 명시한다. 별도의 실제 반환 확인 쌍이 쌓인 뒤 외부 평가로 검증한다.

## 2026-12-07 PR #74 서버 시험 배포

사용자가 열린 PR 브랜치를 먼저 시험 배포하도록 선택했다. 서버의 기존
`feat/supabase-image-storage` 코드와 DB `0020_storage_cleanup_jobs`를 확인한
뒤, 접근 제한된 서버 백업을 만들고 `pg_restore --list`로 읽을 수 있음을
검증했다. 기존 백엔드 이미지에도 복구용 태그를 붙였다. 서버 코드를
PR 브랜치로 전환하고 `0021`~`0024` 마이그레이션을 적용했다.

첫 컨테이너 교체 후 health는 정상이었으나 독립 `storage-worker`가 ORM의
`User` 모델을 등록하지 못해 주기적으로 실패했다. `storage_worker.py`의
모델 import와 별도 프로세스 회귀 테스트를 추가한 `a8f422c`를 PR에
푸시하고 세 서비스를 다시 빌드·교체했다. 수정 후 전체 로컬 테스트는
302개 통과·14개 건너뜀, 서버 이미지의 관련 테스트는 8개 통과였다.

최종 확인에서 서버 코드는 `a8f422c`, Alembic은 `0024_post_location_ids`,
backend·storage-worker·push-worker는 모두 실행 중이었다. 공개 health는
HTTP 200을 반환했다. 실제 DB를 읽는 추천 계산과 추천 API도 오류 없이
후보 5개를 반환했고, 재시작 후 작업자 로그에 새 오류가 없었다.
이 확인은 서비스 경로의 동작 확인이며 실제 사용자 정답 쌍의 정확도나
모든 API 기능을 검증한 것은 아니다. PR은 시험 배포 시점에는 열려 있었으며, 이후 2026-12-07 KST `develop`에 병합됐다. 최종 서비스 버전의 변경과 검증 범위는 [v8 기록](2026-12-11-english-demo-v8.md)을 참고한다.
