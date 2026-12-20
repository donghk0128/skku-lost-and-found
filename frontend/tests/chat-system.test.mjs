import assert from "node:assert/strict";
import test from "node:test";
import { chatAlertContent, chatSystemMessageText } from "../src/lib/chat-system.ts";
import { collectChatAlerts } from "../src/lib/collect-chat-alerts.ts";
import { decodeInbox, emptyInbox, mergeAlerts } from "../src/lib/local-inbox.ts";

test("leave and return notices render in both languages, including previously saved alerts", () => {
  for (const content of ["USER_LEFT", "RETURN_REQUESTED", "RETURN_APPROVAL_SENT", "RETURN_APPROVED", "RETURN_REJECTED", "RETURN_CANCELLED"]) {
    for (const locale of ["ko", "en"]) {
      const translated = chatSystemMessageText(content, locale, "Alex");
      assert.notEqual(translated, content);
      assert.equal(chatAlertContent({ content, sender: "Alex", messageType: "SYSTEM" }, locale), translated);
      assert.equal(chatAlertContent({ content, sender: "Alex" }, locale), translated);
    }
  }
  assert.equal(chatAlertContent({ content: "USER_LEFT", sender: "Alex", messageType: "SYSTEM" }, "ko"), "Alex님이 채팅방을 나갔습니다.");
  assert.equal(chatAlertContent({ content: "USER_LEFT", sender: "Alex", messageType: "SYSTEM" }, "en"), "Alex left the chat.");
  assert.equal(chatAlertContent({ content: "USER_LEFT", sender: "Alex", messageType: "TEXT" }, "ko"), "USER_LEFT");
});

test("system type survives collection, storage and locale changes without translating ordinary text", async () => {
  const message = (id, message_type) => ({ id, sender_id: "peer", sequence: Number(id), message_type,
    content: "USER_LEFT", created_at: "2026-12-15T10:00:00Z" });
  const alerts = await collectChatAlerts({
    rooms: async () => ({ total: 1, items: [{ id: "room", unread_count: 2, last_read_sequence: 0,
      other_nickname: "Alex", post_title: "Wallet", last_message: { sequence: 2 } }] }),
    messages: async () => ({ items: [message("1", "TEXT"), message("2", "SYSTEM")], next_after: 2, has_more: false }),
  }, "me", {}, () => true);
  const saved = decodeInbox(JSON.stringify(mergeAlerts(emptyInbox(), alerts)));
  const system = saved.items.find(item => item.messageType === "SYSTEM");
  const text = saved.items.find(item => item.messageType === "TEXT");
  assert.equal(chatAlertContent(system, "en"), "Alex left the chat.");
  assert.equal(chatAlertContent(system, "ko"), "Alex님이 채팅방을 나갔습니다.");
  assert.equal(chatAlertContent(text, "en"), "USER_LEFT");
});
