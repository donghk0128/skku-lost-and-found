import { useState } from "react";
import { chatAlertContent } from "@/lib/chat-system";
import { useLocalNotifications } from "@/providers/LocalNotificationsProvider";
import { useRouter } from "expo-router";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import ChevronLeftIcon from "@/assets/icons/chevron-left.svg";
import NotificationIcon from "@/components/NotificationIcon";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";

export default function NotificationsScreen() {
  const router = useRouter();
  const { t, locale } = useLocale();
  const { items, loading, error, refresh, markRoomRead } =
    useLocalNotifications();
  const [refreshing, setRefreshing] = useState(false);
  return (
    <SafeAreaView
      style={styles.root}
      edges={["top", "left", "right", "bottom"]}
    >
      <View style={styles.container}>
        <View style={styles.header}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("common.back")}
            onPress={() =>
              router.canGoBack() ? router.back() : router.replace("/")
            }
            style={({ pressed }) => [styles.back, pressed && { opacity: 0.5 }]}
          >
            <ChevronLeftIcon width={24} height={24} color="#000000" />
          </Pressable>
          <Text accessibilityRole="header" style={styles.title}>
            {t("home.notifications")}
          </Text>
          <View style={styles.back} />
        </View>
        {error ? (
          <Pressable onPress={() => void refresh()}>
            <Text accessibilityRole="alert" style={styles.error}>
              {error} · {t("common.retry")}
            </Text>
          </Pressable>
        ) : null}
        <FlatList
          data={items}
          keyExtractor={(item) => item.id}
          showsVerticalScrollIndicator={false}
          contentContainerStyle={[
            styles.list,
            items.length === 0 && { flexGrow: 1, justifyContent: "center" },
          ]}
          refreshing={refreshing}
          onRefresh={() => {
            setRefreshing(true);
            void refresh().finally(() => setRefreshing(false));
          }}
          renderItem={({ item }) => (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${item.sender}, ${chatAlertContent(item, locale) || t(item.image ? "chat.photo" : "notifications.newMessage")}`}
              onPress={() => {
                markRoomRead(item.roomId);
                router.push({
                  pathname: "/chat/[id]",
                  params: { id: item.roomId },
                });
              }}
              style={({ pressed }) => [
                styles.notification,
                pressed && { opacity: 0.6 },
              ]}
            >
              <View style={styles.notificationHeading}>
                <Text
                  numberOfLines={1}
                  style={[styles.sender, item.read && styles.readText]}
                >
                  {t("notifications.chatFrom", { name: item.sender })}
                </Text>
                {!item.read ? <View style={styles.unreadDot} /> : null}
              </View>
              <Text numberOfLines={2} style={styles.message}>
                {chatAlertContent(item, locale) ||
                  t(item.image ? "chat.photo" : "notifications.newMessage")}
              </Text>
              <Text numberOfLines={1} style={styles.postTitle}>
                {item.postTitle}
              </Text>
              <Text style={styles.time}>
                {new Date(item.createdAt).toLocaleString(
                  locale === "ko" ? "ko-KR" : "en-US",
                  {
                    month: "short",
                    day: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                  },
                )}
              </Text>
            </Pressable>
          )}
          ListEmptyComponent={
            loading ? (
              <View style={styles.empty}>
                <ActivityIndicator color={Colors.primary} />
              </View>
            ) : (
              <View style={styles.empty}>
                <View style={styles.emptyIcon} accessible={false}>
                  <NotificationIcon size={32} color="#A6ADB3" />
                </View>
                <Text style={styles.emptyTitle}>
                  {t("notifications.emptyTitle")}
                </Text>
                <Text style={styles.emptyDescription}>
                  {t("notifications.emptyDescription")}
                </Text>
              </View>
            )
          }
        />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  list: { paddingHorizontal: 24, paddingBottom: 32 },
  notification: {
    paddingVertical: 22,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: "#E5E7EB",
    gap: 7,
  },
  notificationHeading: { flexDirection: "row", alignItems: "center", gap: 10 },
  sender: {
    flex: 1,
    color: "#111111",
    fontSize: 15,
    fontFamily: Fonts.pretendardSemiBold,
  },
  readText: { color: "#777777", fontFamily: Fonts.pretendardRegular },
  unreadDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: Colors.primary,
  },
  message: {
    color: "#444444",
    fontSize: 14,
    lineHeight: 22,
    fontFamily: Fonts.pretendardRegular,
  },
  postTitle: {
    color: "#888888",
    fontSize: 12,
    lineHeight: 19,
    fontFamily: Fonts.pretendardRegular,
  },
  time: {
    color: "#AAAAAA",
    fontSize: 12,
    fontFamily: Fonts.pretendardRegular,
    marginTop: 3,
  },
  error: {
    paddingHorizontal: 24,
    paddingVertical: 10,
    color: "#B54747",
    fontSize: 13,
    lineHeight: 20,
  },
  root: { flex: 1, backgroundColor: "#FFFFFF" },
  container: { flex: 1, width: "100%", maxWidth: 640, alignSelf: "center" },
  header: {
    height: 64,
    paddingHorizontal: 18,
    flexDirection: "row",
    alignItems: "center",
  },
  back: { width: 44, height: 44, justifyContent: "center" },
  title: {
    flex: 1,
    textAlign: "center",
    color: "#111111",
    fontSize: 17,
    fontFamily: Fonts.pretendardSemiBold,
  },
  empty: {
    flex: 1,
    paddingHorizontal: 32,
    paddingBottom: 96,
    alignItems: "center",
    justifyContent: "center",
    gap: 10,
  },
  emptyIcon: { marginBottom: 8 },
  emptyTitle: {
    textAlign: "center",
    color: "#333333",
    fontSize: 16,
    fontFamily: Fonts.pretendardMedium,
  },
  emptyDescription: {
    textAlign: "center",
    color: "#999999",
    fontSize: 14,
    lineHeight: 22,
    fontFamily: Fonts.pretendardRegular,
  },
});
