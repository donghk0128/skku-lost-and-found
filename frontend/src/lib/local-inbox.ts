export type ChatAlert = {
  id: string;
  roomId: string;
  messageId: string;
  sequence: number;
  sender: string;
  postTitle: string;
  content: string;
  messageType?: "TEXT" | "IMAGE" | "SYSTEM";
  image: boolean;
  createdAt: string;
  read: boolean;
};
export type LocalInbox = {
  version: 1;
  items: ChatAlert[];
  seen: Record<string, number>;
  readUntil: Record<string, number>;
};
export const emptyInbox = (): LocalInbox => ({
  version: 1,
  items: [],
  seen: {},
  readUntil: {},
});
export function decodeInbox(raw: string | null): LocalInbox {
  if (!raw) return emptyInbox();
  const value = JSON.parse(raw);
  if (
    value?.version !== 1 ||
    !Array.isArray(value.items) ||
    !value.seen ||
    typeof value.seen !== "object" ||
    Array.isArray(value.seen)
  )
    throw Error("Invalid local inbox");
  const items = value.items.filter(
    (item: ChatAlert) =>
      item &&
      [
        item.id,
        item.roomId,
        item.messageId,
        item.sender,
        item.postTitle,
        item.content,
        item.createdAt,
      ].every((field) => typeof field === "string") &&
      Number.isSafeInteger(item.sequence) &&
      item.sequence > 0 &&
      Number.isFinite(Date.parse(item.createdAt)) &&
      typeof item.read === "boolean" &&
      typeof item.image === "boolean",
  );
  const seen: Record<string, number> = {};
  for (const [key, sequence] of Object.entries(value.seen))
    if (
      typeof sequence === "number" &&
      Number.isSafeInteger(sequence) &&
      sequence >= 0
    )
      seen[key] = sequence;
  const readUntil: Record<string, number> = {};
  for (const [key, sequence] of Object.entries(value.readUntil ?? {}))
    if (
      typeof sequence === "number" &&
      Number.isSafeInteger(sequence) &&
      sequence >= 0
    )
      readUntil[key] = sequence;
  return { version: 1, items: items.slice(0, 100), seen, readUntil };
}
export function mergeAlerts(
  state: LocalInbox,
  incoming: ChatAlert[],
): LocalInbox {
  const seen = { ...state.seen };
  const items = new Map(state.items.map((item) => [item.id, item]));
  // Compare against the original watermark: a batch may contain several messages in one room.
  for (const item of incoming) {
    if (item.sequence > (state.seen[item.roomId] ?? 0) && !items.has(item.id))
      items.set(item.id, {
        ...item,
        read: item.read || item.sequence <= (state.readUntil[item.roomId] ?? 0),
      });
    seen[item.roomId] = Math.max(seen[item.roomId] ?? 0, item.sequence);
  }
  return {
    version: 1,
    seen,
    readUntil: state.readUntil,
    items: [...items.values()]
      .sort(
        (a, b) =>
          Date.parse(b.createdAt) - Date.parse(a.createdAt) ||
          b.sequence - a.sequence,
      )
      .slice(0, 100),
  };
}
export function readRoomAlerts(
  state: LocalInbox,
  roomId: string,
  through?: number,
): LocalInbox {
  const sequence =
    through ??
    Math.max(
      0,
      ...state.items
        .filter((item) => item.roomId === roomId)
        .map((item) => item.sequence),
    );
  const watermark = Math.max(state.readUntil[roomId] ?? 0, sequence);
  const changed = state.items.some(
    (item) =>
      item.roomId === roomId && item.sequence <= watermark && !item.read,
  );
  if (!changed && watermark === (state.readUntil[roomId] ?? 0)) return state;
  return {
    ...state,
    readUntil: { ...state.readUntil, [roomId]: watermark },
    items: state.items.map((item) =>
      item.roomId === roomId && item.sequence <= watermark
        ? { ...item, read: true }
        : item,
    ),
  };
}
