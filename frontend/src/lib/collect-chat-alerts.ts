import type { chatApi } from "./chat-api";
import type { ChatAlert } from "./local-inbox";

export async function collectChatAlerts(
  api: Pick<typeof chatApi, "rooms" | "messages">,
  userId: string,
  seen: Record<string, number>,
  active: () => boolean,
  onRead: (roomId: string, sequence: number) => void = () => {},
): Promise<ChatAlert[]> {
  const incoming: ChatAlert[] = [];
  let offset = 0;
  let more = true;
  while (more && active()) {
    const page = await api.rooms(offset);
    if (!active()) return [];
    offset += page.items.length;
    more = page.items.length > 0 && offset < page.total;
    // Sequential reads avoid a burst of requests when the app opens.
    for (const room of page.items) {
      if (!active()) return [];
      onRead(room.id, room.last_read_sequence);
      if (room.is_hidden || room.unread_count === 0) continue;
      let after = Math.max(room.last_read_sequence, seen[room.id] ?? 0);
      if (room.last_message && room.last_message.sequence <= after) continue;
      let messagesRemain = true;
      while (messagesRemain && active()) {
        const messages = await api.messages(room.id, after);
        if (!active()) return [];
        for (const message of messages.items) {
          if (
            !message.sender_id ||
            message.sender_id === userId ||
            message.sequence <= room.last_read_sequence
          )
            continue;
          incoming.push({
            id: `${room.id}:${message.id}`,
            roomId: room.id,
            messageId: message.id,
            sequence: message.sequence,
            sender: room.other_nickname,
            postTitle: room.post_title,
            content: message.content ?? "",
            messageType: message.message_type,
            image: message.message_type === "IMAGE",
            createdAt: message.created_at,
            read: false,
          });
        }
        const next = messages.next_after;
        messagesRemain = messages.has_more && next > after;
        after = next;
      }
    }
  }
  return incoming;
}
