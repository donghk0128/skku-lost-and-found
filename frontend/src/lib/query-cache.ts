type Entry = { expires: number; value?: unknown; pending?: Promise<unknown> };
const entries = new Map<string, Entry>();
const capacity = 160;
let revision = 0;
export function queryCacheRevision() {
  return revision;
}

/** Short-lived, bounded cache. Failed reads and invalidated in-flight reads are never retained. */
export function cachedRead<T>(
  key: string,
  ttl: number,
  read: () => Promise<T>,
): Promise<T> {
  const existing = entries.get(key);
  if (existing?.pending) return existing.pending as Promise<T>;
  if (existing && existing.expires > Date.now())
    return Promise.resolve(existing.value as T);
  const entry: Entry = { expires: 0 };
  const pending = Promise.resolve()
    .then(read)
    .then(
      (value) => {
        if (entries.get(key) === entry) {
          entry.value = value;
          entry.expires = Date.now() + ttl;
          entry.pending = undefined;
        }
        return value;
      },
      (error) => {
        if (entries.get(key) === entry) entries.delete(key);
        throw error;
      },
    );
  entry.pending = pending;
  entries.delete(key);
  entries.set(key, entry);
  while (entries.size > capacity) entries.delete(entries.keys().next().value!);
  return pending;
}

export function invalidateQueries(prefix = "") {
  revision++;
  for (const key of entries.keys())
    if (key.startsWith(prefix)) entries.delete(key);
}

export async function afterPostMutation<T>(
  write: () => Promise<T>,
): Promise<T> {
  const result = await write();
  invalidateQueries("post:");
  invalidateQueries("account:");
  return result;
}
