import { Platform } from "react-native";
import { File, Paths } from "expo-file-system";
import { decodeInbox, type LocalInbox } from "@/lib/local-inbox";
const key = (userId: string) => `chat-inbox-v1-${encodeURIComponent(userId)}`;
export async function loadInbox(userId: string): Promise<LocalInbox> {
  if (Platform.OS === "web")
    return decodeInbox(
      typeof window === "undefined"
        ? null
        : window.localStorage.getItem(key(userId)),
    );
  const file = new File(Paths.document, `${key(userId)}.json`);
  return decodeInbox(file.exists ? await file.text() : null);
}
export function saveInbox(userId: string, state: LocalInbox) {
  const raw = JSON.stringify(state);
  if (Platform.OS === "web") {
    if (typeof window !== "undefined")
      window.localStorage.setItem(key(userId), raw);
    return;
  }
  const file = new File(Paths.document, `${key(userId)}.json`);
  if (!file.exists) file.create();
  file.write(raw);
}
