import {
  actionPopoverMaxWidth,
  actionPopoverOffset,
  actionPopoverStyles,
} from "@/components/action-popover-styles";
import LogoIcon from "@/assets/icons/logo.svg";
import { invalidateQueries } from "@/lib/query-cache";
import { useEffect, useRef, useState } from "react";
import { useIsFocused, useLocalSearchParams, useRouter } from "expo-router";
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from "react-native";
import Svg, { Path } from "react-native-svg";
import { SafeAreaView } from "react-native-safe-area-context";
import { Colors, Fonts } from "@/constants/theme";
import { imageUrl, postsApi, type Post } from "@/lib/posts-api";
import { readSession, writeSession } from "@/lib/session-storage";
import { authApi } from "@/lib/auth-api";
import { chatApi } from "@/lib/chat-api";
import AppModal from "@/components/ui/Modal";
import PostFavoriteButton from "@/components/post-favorite-button";
import { splitPostDescription } from "@/lib/post-description";
import { postLocationText } from "@/lib/post-location";
import { useAuth } from "@/providers/AuthProvider";
import PostLocationMap from "@/components/PostLocationMap";
import { useLocale } from "@/i18n/LocaleProvider";
import ChevronLeftIcon from "@/assets/icons/chevron-left.svg";
import { newVisitId, trackEvent } from "@/lib/event-logging";

const formatDate = (value: string, locale: "en" | "ko") =>
  new Date(value).toLocaleString(locale === "en" ? "en-US" : "ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

export default function PostDetailRoute() {
  const { id, refresh, postType } = useLocalSearchParams<{
    id: string;
    refresh?: string;
    postType?: string;
  }>();
  return (
    <PostDetail key={`${id}-${refresh ?? ""}`} id={id} initialType={postType} />
  );
}

function PostDetail({ id, initialType }: { id: string; initialType?: string }) {
  const visitId = useRef<string | null>(null);
  const viewed = useRef(false);
  const isFocused = useIsFocused();
  const { locale, t, categoryLabel } = useLocale();
  const router = useRouter();
  const { user } = useAuth();
  const { width: windowWidth } = useWindowDimensions();
  const width = Math.min(windowWidth, 640);
  const menuWidth = Math.min(actionPopoverMaxWidth, windowWidth - 32);
  const [post, setPost] = useState<Post | null>(null);
  const [photos, setPhotos] = useState<string[]>([]);
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [photoError, setPhotoError] = useState(false);
  const [page, setPage] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const moreButton = useRef<View>(null);
  const rootView = useRef<View>(null);
  const [menuAnchor, setMenuAnchor] = useState({ top: 64, right: 24 });
  const showMenu = () =>
    moreButton.current?.measureInWindow((x, y, buttonWidth, buttonHeight) => {
      rootView.current?.measureInWindow((rootX, rootY, rootWidth) => {
        setMenuAnchor({
          top: y - rootY + buttonHeight + actionPopoverOffset,
          right: Math.max(16, rootWidth - (x - rootX) - buttonWidth),
        });
        setMenu("actions");
      });
    });
  const [menu, setMenu] = useState<"actions" | "delete" | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [chatError, setChatError] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [openingChat, setOpeningChat] = useState(false);
  const openingChatRef = useRef(false);
  const openChat = async () => {
    if (
      openingChatRef.current ||
      !post ||
      post.status === "COMPLETED" ||
      post.author_id === user?.id
    )
      return;
    openingChatRef.current = true;
    setOpeningChat(true);
    setChatError("");
    try {
      const room = await chatApi.create(id);
      router.push({ pathname: "/chat/[id]", params: { id: room.id } });
    } catch (error) {
      setChatError(
        error instanceof Error ? error.message : t("common.requestFailed"),
      );
    } finally {
      openingChatRef.current = false;
      setOpeningChat(false);
    }
  };
  const pendingDelete = useRef(false);
  const remove = async () => {
    if (pendingDelete.current) return;
    pendingDelete.current = true;
    setDeleting(true);
    setDeleteError("");
    try {
      const session = await readSession();
      if (!session) throw new Error(t("common.loginRequired"));
      const token = await authApi.refresh(session.refresh_token);
      session.access_token = token.access_token;
      await writeSession(session);
      await postsApi.delete(id, session.access_token);
      setMenu(null);
      router.dismissAll();
      router.replace({
        pathname: "/",
        params: {
          board: post?.post_type ?? "LOST",
          refresh: String(Date.now()),
        },
      });
    } catch (error) {
      setDeleteError(
        error instanceof Error ? error.message : t("post.deleteFailed"),
      );
    } finally {
      pendingDelete.current = false;
      setDeleting(false);
    }
  };
  useEffect(() => {
    if (!isFocused) return;
    let active = true;
    async function load() {
      try {
        // Returning from chat may have completed this post while this screen stayed mounted.
        invalidateQueries(`post:detail:${id}`);
        // Start photo/category reads alongside the detail request; no unused recommendation request.
        const assets = Promise.allSettled([
          postsApi.images(id),
          postsApi.categories(),
        ]);
        const result = await postsApi.detail(id);
        if (!active) return;
        setPost(result);
        setLoading(false);
        const [images, categories] = await assets;
        if (!active) return;
        if (images.status === "fulfilled")
          setPhotos(images.value.map((image) => imageUrl(image.content_url)));
        else setPhotoError(true);
        if (categories.status === "fulfilled")
          setCategory(
            categories.value.find((item) => item.id === result.category_id)
              ?.code ?? "",
          );
      } catch (error) {
        if (active) {
          setError(
            error instanceof Error ? error.message : t("common.postLoadFailed"),
          );
          setLoading(false);
        }
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [id, attempt, t, isFocused]);
  useEffect(() => {
    if (!isFocused) {
      viewed.current = false;
      visitId.current = null;
    } else if (post?.id === id && !loading && !viewed.current) {
      viewed.current = true;
      visitId.current = newVisitId();
      trackEvent({
        event_type: "post_view",
        post_id: id,
        visit_id: visitId.current ?? undefined,
      });
    }
  }, [post?.id, id, loading, isFocused]);
  const retry = () => {
    invalidateQueries(`post:detail:${id}`);
    invalidateQueries(`post:images:${id}`);
    setError("");
    setPhotoError(false);
    setAttempt((current) => current + 1);
  };
  const back = () => (router.canGoBack() ? router.back() : router.replace("/"));
  const resolvedType = post?.post_type ?? initialType;
  const lost = resolvedType === "LOST";
  const header = (
    <View style={[styles.header, { maxWidth: 640 }]}>
      <Pressable
        onPress={back}
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        style={styles.back}
      >
        <ChevronLeftIcon width={24} height={24} color={"#000000"} />
      </Pressable>
      <Text style={styles.headerTitle}>
        {resolvedType === "LOST"
          ? t("post.lostDetail")
          : resolvedType === "FOUND"
            ? t("post.foundDetail")
            : t("post.detail")}
      </Text>
      {post && post.author_id === user?.id ? (
        <Pressable
          accessibilityRole="button"
          ref={moreButton}
          accessibilityLabel={t("post.moreOptions")}
          onPress={showMenu}
          style={styles.back}
        >
          <Text style={styles.more}>⋮</Text>
        </Pressable>
      ) : (
        <View style={styles.back} />
      )}
    </View>
  );
  if (loading || !post)
    return (
      <SafeAreaView
        ref={rootView}
        style={styles.root}
        edges={["top", "left", "right"]}
      >
        {header}
        <View style={styles.state}>
          {loading ? (
            <ActivityIndicator color={Colors.primary} />
          ) : (
            <>
              <Text style={styles.error}>{error}</Text>
              <Pressable onPress={retry}>
                <Text style={styles.link}>{t("common.retry")}</Text>
              </Pressable>
            </>
          )}
        </View>
      </SafeAreaView>
    );
  const isOwnPost = post.author_id === user?.id;
  const content = splitPostDescription(post.description);
  const locationText = postLocationText(post, locale);
  const details = [
    category ? [t("post.category"), categoryLabel(category)] : null,
    post.item_name ? [t("post.itemName"), post.item_name] : null,
    post.event_start_at && post.event_end_at
      ? [
          lost ? t("post.estimatedLostTime") : t("post.foundTime"),
          post.event_start_at === post.event_end_at
            ? formatDate(post.event_start_at, locale)
            : `${formatDate(post.event_start_at, locale)}\n~ ${formatDate(post.event_end_at, locale)}`,
        ]
      : null,
    locationText
      ? [lost ? t("post.lostPlace") : t("post.foundPlace"), locationText]
      : null,
  ].filter((item): item is string[] => item !== null);
  return (
    <SafeAreaView
      ref={rootView}
      style={styles.root}
      edges={["top", "left", "right"]}
    >
      {header}
      <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
        {photos.length ? (
          <View style={styles.hero}>
            <ScrollView
              key={`${id}-${attempt}`}
              horizontal
              pagingEnabled
              showsHorizontalScrollIndicator={false}
              onMomentumScrollEnd={(event) =>
                setPage(Math.round(event.nativeEvent.contentOffset.x / width))
              }
            >
              {photos.map((uri, index) => (
                <View
                  key={uri}
                  style={{ width, height: Math.min(width * 0.85, 420) }}
                >
                  <Image
                    source={{ uri }}
                    style={styles.heroImage}
                    resizeMode="cover"
                    accessibilityLabel={t("post.photoAccessibility", {
                      index: index + 1,
                    })}
                    onError={() => setPhotoError(true)}
                  />
                </View>
              ))}
            </ScrollView>
            <View style={styles.counter}>
              <Text style={styles.counterText}>
                {page + 1} / {photos.length}
              </Text>
            </View>
          </View>
        ) : null}
        {photoError ? (
          <Pressable onPress={retry} style={styles.photoFeedback}>
            <Text style={styles.small}>{t("common.imageLoadFailed")}</Text>
          </Pressable>
        ) : null}
        <View style={styles.body}>
          <View style={styles.badges}>
            <View
              style={[
                styles.badge,
                lost ? styles.lostBadge : styles.foundBadge,
              ]}
            >
              <Text style={[styles.badgeText, !lost && styles.foundText]}>
                {lost ? t("post.lostBadge") : t("post.foundBadge")}
              </Text>
            </View>
            <View style={styles.statusBadge}>
              <Text style={styles.statusText}>
                {post.status === "OPEN"
                  ? lost
                    ? t("post.searching")
                    : t("post.findingOwner")
                  : t("post.completed")}
              </Text>
            </View>
          </View>
          <View style={styles.titleRow}>
            <Text style={[styles.title, { flex: 1, minWidth: 0 }]}>
              {post.title}
            </Text>
          </View>
          <View style={styles.authorRow}>
            <LogoIcon width={36} height={36} />
            <View style={styles.authorCopy}>
              <Text style={styles.author}>
                {post.author_nickname ??
                  (post.author_id === user?.id
                    ? user.nickname
                    : t("common.postAuthor"))}
              </Text>
              <Text style={styles.small}>
                {formatDate(post.created_at, locale)}
              </Text>
            </View>
          </View>
          <View style={styles.divider} />
          <Text selectable style={styles.description}>
            {content.body}
          </Text>
          {details.length ? (
            <View style={styles.infoCard}>
              <Text style={styles.sectionTitle}>{t("post.itemInfo")}</Text>
              {details.map(([label, value]) => (
                <View key={label} style={styles.infoRow}>
                  <Text style={styles.infoLabel}>{label}</Text>
                  <Text selectable style={styles.infoValue}>
                    {value}
                  </Text>
                </View>
              ))}
            </View>
          ) : null}
          {post.latitude !== null && post.longitude !== null ? (
            <PostLocationMap
              latitude={post.latitude}
              longitude={post.longitude}
            />
          ) : null}
        </View>
      </ScrollView>
      <SafeAreaView edges={["bottom"]} style={styles.chatBar}>
        {chatError && !menu ? (
          <Text accessibilityRole="alert" style={styles.confirmError}>
            {chatError}
          </Text>
        ) : null}
        <View style={styles.chatBarContent}>
          <View style={styles.chatActions}>
            {!isOwnPost ? <PostFavoriteButton key={id} postId={id} /> : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t(
                post.status === "COMPLETED"
                  ? "post.chatCompleted"
                  : "post.chat",
              )}
              accessibilityHint={
                post.status === "COMPLETED"
                  ? t("post.chatCompletedHint")
                  : isOwnPost
                    ? t("post.ownPost")
                    : undefined
              }
              accessibilityState={{
                disabled:
                  isOwnPost || post.status === "COMPLETED" || openingChat,
                busy: openingChat,
              }}
              disabled={isOwnPost || post.status === "COMPLETED" || openingChat}
              onPress={() => {
                void openChat();
              }}
              style={[
                styles.chatButton,
                (isOwnPost || post.status === "COMPLETED") &&
                  styles.chatButtonDisabled,
              ]}
            >
              {openingChat ? (
                <ActivityIndicator
                  size="small"
                  color="#FFFFFF"
                  accessibilityLabel={t("common.loading")}
                />
              ) : (
                <Text
                  style={[
                    styles.chatButtonText,
                    (isOwnPost || post.status === "COMPLETED") &&
                      styles.chatButtonTextDisabled,
                  ]}
                >
                  {t(
                    post.status === "COMPLETED"
                      ? "post.chatCompleted"
                      : "post.chat",
                  )}
                </Text>
              )}
            </Pressable>
          </View>
          {isOwnPost || post.status === "COMPLETED" ? (
            <Text style={styles.chatHint}>
              {t(
                post.status === "COMPLETED"
                  ? "post.chatCompletedHint"
                  : "post.ownPost",
              )}
            </Text>
          ) : null}
        </View>
      </SafeAreaView>
      {menu === "actions" ? (
        <View style={styles.popoverLayer}>
          <Pressable
            style={StyleSheet.absoluteFill}
            onPress={() => setMenu(null)}
            accessibilityLabel={t("post.closeMenu")}
          />
          <View
            style={[
              actionPopoverStyles.card,
              { ...menuAnchor, width: menuWidth },
            ]}
            accessibilityViewIsModal
          >
            <Pressable
              accessibilityRole="button"
              style={({ pressed }) => [
                actionPopoverStyles.item,
                pressed && actionPopoverStyles.itemPressed,
              ]}
              onPress={() => {
                setMenu(null);
                router.push({
                  pathname: "/create-post",
                  params: { type: post.post_type, editId: id },
                });
              }}
            >
              <Svg
                width={20}
                height={20}
                viewBox="0 0 24 24"
                fill="none"
                stroke="#555555"
                strokeWidth={1.6}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <Path d="m16 3 5 5M3 21l5-1L21 7a2.1 2.1 0 0 0-5-5L3 15z" />
              </Svg>
              <Text style={actionPopoverStyles.text}>{t("post.edit")}</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              style={({ pressed }) => [
                actionPopoverStyles.item,
                pressed && actionPopoverStyles.itemPressed,
              ]}
              onPress={() => {
                setDeleteError("");
                setMenu("delete");
              }}
            >
              <Svg
                width={20}
                height={20}
                viewBox="0 0 24 24"
                fill="none"
                stroke="#555555"
                strokeWidth={1.6}
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <Path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7" />
              </Svg>
              <Text style={actionPopoverStyles.text}>{t("post.delete")}</Text>
            </Pressable>
          </View>
        </View>
      ) : null}
      <AppModal
        visible={menu === "delete"}
        title={t("post.confirmDeleteTitle")}
        description={t("post.confirmDeleteMessage")}
        confirmLabel={deleting ? t("post.deleting") : t("post.delete")}
        cancelLabel={t("post.cancelDelete")}
        loading={deleting}
        errorMessage={deleteError}
        onConfirm={() => void remove()}
        onClose={() => {
          setMenu(null);
          setDeleteError("");
        }}
      />
    </SafeAreaView>
  );
}
const styles = StyleSheet.create({
  popoverLayer: {
    position: "absolute",
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    zIndex: 100,
  },
  confirmError: { fontSize: 12, lineHeight: 18, color: "#555" },
  more: { fontSize: 30, color: "#333" },
  root: { flex: 1, backgroundColor: "#FFF" },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  scroll: { flex: 1 },
  chatBar: {
    flexShrink: 0,
    backgroundColor: "#FFF",
    borderTopWidth: 1,
    borderTopColor: "#EDF0EE",
  },
  chatBarContent: {
    width: "100%",
    maxWidth: 640,
    alignSelf: "center",
    paddingHorizontal: 24,
    paddingTop: 14,
    paddingBottom: 12,
    gap: 8,
  },
  chatActions: { flexDirection: "row", alignItems: "center", gap: 12 },
  chatButton: {
    flex: 1,
    minHeight: 52,
    borderRadius: 14,
    paddingHorizontal: 20,
    paddingVertical: 14,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: Colors.primary,
  },
  chatButtonDisabled: { backgroundColor: "#E7ECE9" },
  chatButtonText: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 16,
    lineHeight: 24,
    color: "#FFF",
  },
  chatButtonTextDisabled: { color: "#7D8982" },
  chatHint: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 12,
    lineHeight: 18,
    color: "#8C9690",
    textAlign: "center",
  },
  header: {
    width: "100%",
    alignSelf: "center",
    height: 58,
    paddingHorizontal: 16,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  back: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  headerTitle: {
    fontFamily: Fonts.pretendardMedium,
    fontSize: 16,
    color: "#333",
  },
  content: {
    width: "100%",
    maxWidth: 640,
    alignSelf: "center",
    paddingBottom: 48,
  },
  hero: { backgroundColor: "#F6F8F7" },
  heroImage: { width: "100%", height: "100%" },
  counter: {
    position: "absolute",
    bottom: 16,
    right: 24,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
    backgroundColor: "rgba(0,0,0,0.5)",
  },
  counterText: {
    color: "white",
    fontSize: 12,
    fontFamily: Fonts.pretendardMedium,
  },
  body: { padding: 24, gap: 20 },
  badges: { flexDirection: "row", gap: 8 },
  badge: { paddingHorizontal: 12, paddingVertical: 7, borderRadius: 9 },
  lostBadge: { backgroundColor: Colors.softgreen },
  foundBadge: { backgroundColor: Colors.softblue },
  badgeText: {
    color: Colors.primary,
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 12,
  },
  foundText: { color: "#4D6B9D" },
  statusBadge: {
    backgroundColor: "#F3F4F3",
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 9,
  },
  statusText: {
    color: "#777",
    fontSize: 12,
    fontFamily: Fonts.pretendardMedium,
  },
  title: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 25,
    lineHeight: 35,
    letterSpacing: -0.6,
    color: "#17251F",
  },
  authorRow: { flexDirection: "row", alignItems: "center", gap: 11 },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "#EDF2EF",
    alignItems: "center",
    justifyContent: "center",
  },
  avatarText: { color: Colors.primary, fontFamily: Fonts.pretendardMedium },
  authorCopy: { gap: 5 },
  author: { fontFamily: Fonts.pretendardMedium, fontSize: 13, color: "#444" },
  small: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 12,
    color: "#8C9690",
    lineHeight: 18,
  },
  divider: { height: 1, backgroundColor: "#EDF0EE", marginVertical: 4 },
  description: {
    color: "#3D4741",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 16,
    lineHeight: 28,
  },
  infoCard: {
    marginTop: 12,
    backgroundColor: "#F7F9F8",
    padding: 20,
    borderRadius: 20,
    gap: 20,
  },
  sectionTitle: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 17,
    color: "#23382C",
  },
  infoRow: { flexDirection: "row", alignItems: "flex-start", gap: 16 },
  infoLabel: {
    width: 88,
    fontFamily: Fonts.pretendardRegular,
    color: "#8A938D",
    fontSize: 13,
    lineHeight: 22,
  },
  infoValue: {
    flex: 1,
    color: "#3E4B43",
    fontFamily: Fonts.pretendardMedium,
    fontSize: 14,
    lineHeight: 22,
  },
  related: {
    marginTop: 12,
    borderTopWidth: 8,
    borderColor: "#F7F9F8",
    paddingTop: 28,
    gap: 18,
  },
  sectionHeader: { paddingHorizontal: 24, gap: 6 },
  cards: { paddingHorizontal: 24, gap: 14 },
  recommendation: { width: 140, gap: 8 },
  recommendationImage: { width: 140, height: 125, borderRadius: 16 },
  placeholder: {
    backgroundColor: "#F1F4F2",
    alignItems: "center",
    justifyContent: "center",
  },
  placeholderText: { color: "#9BA49F", fontSize: 12 },
  recommendationTitle: {
    fontFamily: Fonts.pretendardMedium,
    color: "#333",
    fontSize: 14,
    lineHeight: 20,
  },
  state: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 28,
    gap: 20,
  },
  error: { color: "#B54747", textAlign: "center" },
  link: {
    color: Colors.primary,
    padding: 16,
    fontFamily: Fonts.pretendardMedium,
  },
  photoFeedback: { padding: 16, alignItems: "center" },
});
