# Supabase Storage 이미지 전환

게시글과 채팅 사진은 비공개 `skku-images` 버킷의 `posts/`, `chat/` 경로에 저장한다. DB의 `storage_key` 형식과 기존 API 주소는 유지한다. 서버가 기존 게시글 공개 여부와 채팅방 멤버십을 확인한 뒤 이미지를 전달한다. Storage 비밀 키는 서버의 `backend/.env`에만 둔다.

## 운영 전환 순서

1. Supabase Dashboard의 Storage에서 **Private** 버킷 `skku-images`를 만든다. 허용 MIME 유형은 `image/jpeg`, `image/png`, `image/webp`로 설정한다. 버킷 크기 제한을 MB 단위로 입력해야 한다면 6 MB로 둔다. 앱은 실제 업로드를 파일당 5 MiB 이하로 제한한다. 버킷을 Public으로 바꾸지 않는다.
2. 운영 DB와 기존 Docker 이미지 볼륨을 백업하거나 복구 가능한 상태로 둔다. 아래 정리 작업은 기존 이미지의 DB 참조와 사진만 있는 채팅 메시지를 삭제한다. 채팅 메시지에 텍스트가 함께 있으면 텍스트 메시지로 남긴다.
3. 새 코드를 서버에 가져온 뒤 기존 `skku-finder-api:local` 이미지에 복구용 태그를 붙인다. 저장소 루트에서 `docker compose -f compose.deploy.yaml build backend`로 새 이미지를 만든다. 이미지 빌드만으로 실행 중인 백엔드는 바뀌지 않는다. 사진 업로드가 없도록 기존 백엔드를 잠시 중지한다.
4. 저장소 루트에서 `docker compose -f compose.deploy.yaml run --rm --no-deps backend python -m scripts.discard_legacy_images`로 건수를 확인한다. 출력된 `post_images`, `chat_images` 건수를 각각 넣어 같은 명령에 `--apply --expected-post-images N --expected-chat-images M`을 추가한다. 건수가 바뀌면 작업이 중단된다. 다시 건수를 확인한다.
5. `backend/.env`에 `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, `SUPABASE_STORAGE_BUCKET=skku-images`를 넣는다. 키는 Supabase 서버용 secret key이며 Git에 커밋하지 않는다. 새 백엔드를 시작한다.
6. 테스트 게시글 사진과 채팅 사진을 각각 업로드·조회한다. 비회원이 채팅 사진을 읽지 못하는지 확인한다. 업로드한 사진이 버킷의 각 경로에 나타나는지도 확인한다.
7. 정상 동작이 확인된 뒤 기존 `skku-post-images` Docker 볼륨을 별도로 정리한다. Compose는 이제 이 볼륨을 마운트하지 않는다.

Storage 연결 오류가 나면 새 백엔드 배포를 되돌리고 기존 볼륨을 유지한다. 오래된 이미지의 DB 참조를 정리했다면 백엔드 롤백으로도 그 참조는 복구되지 않으므로, 필요할 때만 DB 백업을 복원한다.
