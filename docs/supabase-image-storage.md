# Shared image storage policy

Posts and chat share private Supabase Storage and a durable cleanup worker. Feature APIs and upload limits are defined in the [posts guide](../backend/app/posts/README.md) and [chat guide](../backend/app/chat/README.md). Configuration and service updates belong in the [backend guide](../backend/README.md) and [deployment guide](../deploy/README.md).

## Storage and access contract

- The configured bucket is private; the default name is `skku-images`. Post objects use `posts/` and chat objects use `chat/`.
- Database image rows store a `storage_key` under a post or room UUID. The storage adapter prepends the namespace; the key itself is not a public download URL.
- Supabase credentials stay on the server. Clients upload and retrieve images through application APIs, which enforce MIME/file-signature validation and access rules.
- Post photos follow post visibility and can be read without authentication when the post is visible. Chat photos require membership in the room, including retained history after the other participant withdraws.
- AI photo analysis uses image bytes in memory. It does not persist originals to this bucket; publishing an AI-assisted post uses the normal post photo flow.

## Upload and cleanup lifecycle

Before an upload reaches Storage, the backend commits a cleanup job with a ten-minute delay. Saving the image metadata removes that job in the same database transaction. A failed or ambiguous upload leaves durable cleanup work, even if the immediate deletion attempt fails.

The worker locks a ready job and checks whether its object is still referenced by the corresponding post/chat image table. Referenced objects are preserved and the job is removed. Unreferenced objects are deleted; an already missing object counts as success. Storage errors leave the job pending and schedule another attempt with increasing delay.

Account withdrawal commits deletion of database records and registration of file-deletion jobs together. Physical file deletion is asynchronous and may finish after the account request succeeds. Chat rooms left by all participants also queue photo cleanup. History and photos remain available when another participant retains access.

Database transactions and Storage operations do not form one atomic transaction. API and worker versions must agree on cleanup records, and the worker must remain running for pending jobs to complete. Soft-deleting a post hides its photos through the API but does not itself queue physical file deletion.

The implementation is defined by [storage.py](../backend/app/posts/storage.py), [storage_jobs.py](../backend/app/posts/storage_jobs.py), and the [cleanup worker](../backend/app/posts/storage_worker.py).
