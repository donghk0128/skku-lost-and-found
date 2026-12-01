# Supabase Storage 이미지 전환

게시글과 채팅 사진은 비공개 `skku-images` 버킷의 `posts/`, `chat/` 경로에 저장한다. DB의 `storage_key` 형식과 기존 API 주소는 유지한다. 서버가 기존 게시글 공개 여부와 채팅방 멤버십을 확인한 뒤 이미지를 전달한다. Storage 비밀 키는 서버의 `backend/.env`에만 둔다.

## 운영 전환 순서

1. Supabase Dashboard의 Storage에서 **Private** 버킷 `skku-images`를 만든다. 허용 MIME 유형은 `image/jpeg`, `image/png`, `image/webp`로 설정한다. 버킷 크기 제한을 MB 단위로 입력해야 한다면 6 MB로 둔다. 앱은 실제 업로드를 파일당 5 MiB 이하로 제한한다. 버킷을 Public으로 바꾸지 않는다.
2. 운영 DB와 기존 Docker 이미지 볼륨을 백업하거나 복구 가능한 상태로 둔다. 아래 정리 작업은 기존 이미지의 DB 참조를 삭제한다. 사진이 있던 채팅 메시지는 순서와 읽음 위치를 지키기 위해 텍스트 메시지로 남긴다. 사진만 있던 메시지에는 안내 문구를 넣는다.
3. 새 코드를 서버에 가져온 뒤 기존 `skku-finder-api:local` 이미지에 복구용 태그를 붙인다. 저장소 루트에서 `docker compose -f compose.deploy.yaml build backend`로 새 이미지를 만든다. 이미지 빌드만으로 실행 중인 백엔드는 바뀌지 않는다. 사진 업로드가 없도록 기존 백엔드를 잠시 중지한다.
4. 저장소 루트에서 `docker compose -f compose.deploy.yaml run --rm --no-deps backend python -m scripts.discard_legacy_images`로 건수를 확인한다. 출력된 `post_images`, `chat_images` 건수를 각각 넣어 같은 명령에 `--apply --expected-post-images N --expected-chat-images M`을 추가한다. 건수가 바뀌면 작업이 중단된다. 다시 건수를 확인한다.
5. `backend/.env`에 `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, `SUPABASE_STORAGE_BUCKET=skku-images`를 넣는다. 키는 Supabase 서버용 secret key이며 Git에 커밋하지 않는다. `alembic upgrade head`로 DB를 먼저 갱신한 뒤 새 백엔드와 `storage-worker`를 시작한다.
6. 테스트 게시글 사진과 채팅 사진을 각각 업로드·조회한다. 비회원이 채팅 사진을 읽지 못하는지 확인한다. 업로드한 사진이 버킷의 각 경로에 나타나는지도 확인한다.
7. 정상 동작이 확인된 뒤 기존 `skku-post-images` Docker 볼륨을 별도로 정리한다. Compose는 이제 이 볼륨을 마운트하지 않는다.

Storage 연결 오류가 나면 새 백엔드 배포를 되돌리고 기존 볼륨을 유지한다. 오래된 이미지의 DB 참조를 정리했다면 백엔드 롤백으로도 그 참조는 복구되지 않으므로, 필요할 때만 DB 백업을 복원한다.

## 2026-12-01 적용 결과

- GitHub 푸시 없이 로컬 기능 브랜치의 Git 번들을 EC2에 전달했다. EC2의 `develop` 기준 커밋은 로컬과 같았고, 서버의 기존 `secrets/` 파일은 유지했다. 이전 API 이미지를 `skku-finder-api:pre-supabase-20261201`로 태그했다.
- 새 백엔드 이미지의 환경 설정에서 PostgreSQL과 Storage의 Supabase 프로젝트 ID가 같음을 확인했다. EC2 컨테이너에서 `posts/` 이미지 업로드·조회·삭제가 성공했다. 로컬에서는 `posts/`와 `chat/` 모두 업로드·조회·삭제, 비인증 다운로드 차단을 확인했다.
- 기존 백엔드를 잠시 멈추고 정리 스크립트로 `post_images` 3건, `chat_message_images` 0건, 이미지 채팅 메시지 0건을 확인한 뒤 건수 대조 옵션으로 적용했다. 적용 후 두 이미지 참조 테이블은 모두 0건이었다.
- 새 백엔드는 `healthy`, 공개 `/api/v1/health`와 `/api/v1/posts`는 HTTP 200이었다. EC2에서 기존 테스트 게시글에 인증된 이미지 API 업로드와 `content_url` 재조회를 실행했고, 파일·DB 기록을 즉시 삭제했다. Caddy와 기존 푸시 작업자도 계속 실행 중이었다. 사용자도 앱에서 사진이 Supabase Storage에 올라오는 것을 확인했다.
- 전환 검증 후 사용자 요청에 따라 미사용 `skku-post-images` Docker 볼륨을 삭제했다. 사용 중인 컨테이너가 없음을 확인한 뒤 삭제했으며, 백엔드는 계속 `healthy`, 공개 health API는 HTTP 200이었다.
- 로컬 `backend/.env`의 오래된 `DATABASE_URL`은 운영 백엔드가 사용하는 프로젝트와 다르다. 운영 EC2의 DB 연결은 정상이다. 로컬 DB 작업 전에는 로컬 DB 주소를 갱신해야 한다.

## PR 리뷰 수정 후 배포

이 수정본은 아직 EC2에 반영되지 않았다. `0020_storage_cleanup_jobs` 마이그레이션을 먼저 적용한 뒤 백엔드와 `storage-worker`를 같은 버전으로 띄운다. 사진 업로드 응답이 끊겨 저장 여부가 불확실해도 DB의 정리 작업이 남는다. 작업자는 10분 뒤 참조가 없는 파일만 삭제한다. 탈퇴 때에는 DB 삭제와 사진 삭제 작업 등록을 한 트랜잭션으로 완료하고, 파일 삭제는 작업자가 재시도한다. 작업자 실행 상태를 배포 후 확인한다.

로컬 Compose를 새로 띄울 때도 `backend/.env`에 Storage 설정을 넣고 `alembic upgrade head`를 먼저 실행한다. 기존 로컬 DB에 이전 볼륨 사진 참조가 있다면 `discard_legacy_images`를 점검 모드와 `--apply` 모드로 실행한 후 백엔드를 시작한다. 이 작업은 로컬 DB의 기존 사진 참조를 버린다. Compose는 더 이상 이전 사진 볼륨을 마운트하지 않는다.
