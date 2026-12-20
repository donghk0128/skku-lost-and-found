import { collectChatAlerts } from "@/lib/collect-chat-alerts";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AppState } from "react-native";
import { useAuth } from "@/providers/AuthProvider";
import { chatApi } from "@/lib/chat-api";
import {
  emptyInbox,
  mergeAlerts,
  readRoomAlerts,
  type ChatAlert,
  type LocalInbox,
} from "@/lib/local-inbox";
import { loadInbox, saveInbox } from "@/lib/local-inbox-storage";
import { t } from "@/i18n";

type InboxContext = {
  items: ChatAlert[];
  loading: boolean;
  error: string;
  unreadCount: number;
  refresh: () => Promise<void>;
  markRoomRead: (roomId: string, through?: number) => void;
};
const fallback: InboxContext = {
  items: [],
  loading: false,
  error: "",
  unreadCount: 0,
  refresh: async () => {},
  markRoomRead: () => {},
};
const Context = createContext<InboxContext>(fallback);
export function useLocalNotifications() {
  return useContext(Context);
}
export default function LocalNotificationsProvider({
  children,
}: {
  children: ReactNode;
}) {
  const { user } = useAuth();
  return user ? (
    <UserInbox key={user.id} userId={user.id}>
      {children}
    </UserInbox>
  ) : (
    <Context.Provider value={fallback}>{children}</Context.Provider>
  );
}
function UserInbox({
  userId,
  children,
}: {
  userId: string;
  children: ReactNode;
}) {
  const [state, setState] = useState(emptyInbox);
  const stateRef = useRef<LocalInbox>(emptyInbox());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const syncRef = useRef<() => Promise<void>>(async () => {});
  const commit = useCallback(
    (next: LocalInbox) => {
      stateRef.current = next;
      setState(next);
      try {
        saveInbox(userId, next);
      } catch {
        setError(t("notifications.storageFailed"));
      }
    },
    [userId],
  );
  useEffect(() => {
    let active = true;
    let running: Promise<void> | null = null;
    const hydrate = loadInbox(userId)
      .then((saved) => {
        if (!active) return;
        stateRef.current = saved;
        setState(saved);
        if (saved.items.length) setLoading(false);
      })
      .catch(() => {
        if (active) setError(t("notifications.storageFailed"));
      });
    const sync = () => {
      if (!active || AppState.currentState !== "active")
        return Promise.resolve();
      if (running) return running;
      running = (async () => {
        await hydrate;
        if (!active) return;
        try {
          setError("");
          const incoming = await collectChatAlerts(
            chatApi,
            userId,
            stateRef.current.seen,
            () => active,
            (roomId, through) => {
              const next = readRoomAlerts(stateRef.current, roomId, through);
              if (next !== stateRef.current) commit(next);
            },
          );
          if (active && incoming.length)
            commit(mergeAlerts(stateRef.current, incoming));
        } catch {
          if (active) setError(t("notifications.syncFailed"));
        } finally {
          if (active) setLoading(false);
        }
      })().finally(() => {
        running = null;
      });
      return running;
    };
    syncRef.current = sync;
    void sync();
    const interval = setInterval(() => {
      void sync();
    }, 30000);
    const subscription = AppState.addEventListener("change", (next) => {
      if (next === "active") void sync();
    });
    return () => {
      active = false;
      clearInterval(interval);
      subscription.remove();
      syncRef.current = async () => {};
    };
  }, [commit, userId]);
  const refresh = useCallback(() => syncRef.current(), []);
  const markRoomRead = useCallback(
    (roomId: string, through?: number) => {
      const next = readRoomAlerts(stateRef.current, roomId, through);
      if (next !== stateRef.current) commit(next);
    },
    [commit],
  );
  const value = useMemo(
    () => ({
      items: state.items,
      loading,
      error,
      unreadCount: state.items.filter((item) => !item.read).length,
      refresh,
      markRoomRead,
    }),
    [state.items, loading, error, refresh, markRoomRead],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
