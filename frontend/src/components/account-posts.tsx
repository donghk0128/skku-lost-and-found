import { invalidateQueries, queryCacheRevision } from "@/lib/query-cache";
import { useCallback, useEffect, useRef, useState } from "react";
import { useFocusEffect } from "expo-router";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import {
  AccountButton,
  AccountError,
  AccountScreen,
  accountStyles as s,
} from "@/components/account-screen";
import { PostRow } from "@/components/post-board";
import { accountApi } from "@/lib/account-api";
import { postsApi, type Category, type Post } from "@/lib/posts-api";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";

export default function AccountPosts({
  favorites = false,
}: {
  favorites?: boolean;
}) {
  const { t } = useLocale();
  const [type, setType] = useState<"LOST" | "FOUND">("LOST");
  return (
    <AccountScreen
      title={t(favorites ? "account.favorites" : "account.myPosts")}
      scroll={false}
    >
      <View accessibilityRole="tablist" style={styles.tabs}>
        {(["LOST", "FOUND"] as const).map((value) => (
          <Pressable
            key={value}
            accessibilityRole="tab"
            accessibilityState={{ selected: type === value }}
            onPress={() => setType(value)}
            style={({ pressed }) => [
              styles.tab,
              type === value && styles.selectedTab,
              pressed && { opacity: 0.6 },
            ]}
          >
            <Text
              style={[styles.tabText, type === value && styles.selectedText]}
            >
              {t(value === "LOST" ? "account.lostPosts" : "account.foundPosts")}
            </Text>
          </Pressable>
        ))}
      </View>
      <AccountPostList
        key={`${favorites}-${type}`}
        favorites={favorites}
        type={type}
      />
    </AccountScreen>
  );
}

function AccountPostList({
  favorites,
  type,
}: {
  favorites: boolean;
  type: "LOST" | "FOUND";
}) {
  const { locale, t } = useLocale();
  const [items, setItems] = useState<Post[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const nextOffset = useRef(0);
  const lastLoad = useRef({ at: 0, revision: -1 });
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const requests = useRef({ generation: 0, busy: false });
  useEffect(() => {
    let active = true;
    postsApi
      .categories()
      .then((rows) => {
        if (active) setCategories(rows);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const load = useCallback(
    async (offset: number, userRefresh = false) => {
      if (requests.current.busy && offset > 0) return;
      const version =
        offset === 0
          ? ++requests.current.generation
          : requests.current.generation;
      requests.current.busy = true;
      setLoading(true);
      setRefreshing(userRefresh);
      setLoadingMore(offset > 0);
      setError("");
      try {
        if (userRefresh)
          invalidateQueries(favorites ? "account:favorites:" : "account:mine:");
        const page = favorites
          ? await accountApi.favorites(offset, type)
          : await accountApi.myPosts(type, offset);
        if (version !== requests.current.generation) return;
        setItems((current) =>
          offset === 0
            ? page.items
            : [
                ...current,
                ...page.items.filter(
                  (item) => !current.some((row) => row.id === item.id),
                ),
              ],
        );
        lastLoad.current = { at: Date.now(), revision: queryCacheRevision() };
        const cursor =
          "nextOffset" in page && typeof page.nextOffset === "number"
            ? page.nextOffset
            : offset + page.items.length;
        nextOffset.current = cursor;
        setHasMore(
          "hasMore" in page && typeof page.hasMore === "boolean"
            ? page.hasMore
            : page.items.length > 0 && cursor < page.total,
        );
      } catch (e) {
        if (version === requests.current.generation)
          setError(e instanceof Error ? e.message : t("common.postLoadFailed"));
      } finally {
        if (version === requests.current.generation) {
          requests.current.busy = false;
          setLoading(false);
          setRefreshing(false);
          setLoadingMore(false);
        }
      }
    },
    [favorites, type, t],
  );

  useFocusEffect(
    useCallback(() => {
      const state = requests.current;
      if (
        Date.now() - lastLoad.current.at >= 20000 ||
        lastLoad.current.revision !== queryCacheRevision()
      ) {
        void load(0);
      } else {
        setLoading(false);
        setRefreshing(false);
        setLoadingMore(false);
      }
      return () => {
        state.generation++;
        state.busy = false;
      };
    }, [load]),
  );

  return (
    <FlatList
      data={items}
      extraData={locale}
      keyExtractor={(item) => item.id}
      style={{ flex: 1 }}
      contentContainerStyle={{ flexGrow: 1, paddingBottom: 28 }}
      renderItem={({ item }) => (
        <PostRow
          post={item}
          category={categories.find(
            (category) => category.id === item.category_id,
          )}
          showAuthor={favorites}
        />
      )}
      refreshing={refreshing}
      onRefresh={() => void load(0, true)}
      onEndReached={() => {
        if (!loading && !error && hasMore) void load(nextOffset.current);
      }}
      onEndReachedThreshold={0.3}
      ListEmptyComponent={
        !loading && !error ? (
          <Text style={[s.copy, { textAlign: "center", paddingVertical: 48 }]}>
            {t(favorites ? "account.noFavorites" : "account.noPosts")}
          </Text>
        ) : null
      }
      ListFooterComponent={
        <View style={{ paddingVertical: 24, gap: 12 }}>
          {loading && (items.length === 0 || loadingMore) ? (
            <ActivityIndicator color={Colors.primary} />
          ) : null}
          <AccountError message={error} />
          {error ? (
            <AccountButton
              label={t("common.retry")}
              secondary
              onPress={() => void load(nextOffset.current)}
            />
          ) : null}
        </View>
      }
    />
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: "row", alignSelf: "flex-start", gap: 20 },
  tab: {
    minHeight: 40,
    paddingHorizontal: 8,
    paddingBottom: 4,
    justifyContent: "center",
    borderBottomWidth: 2,
    borderBottomColor: "transparent",
  },
  selectedTab: { borderBottomColor: "#191D24" },
  tabText: {
    color: "#929BA7",
    fontSize: 16,
    fontFamily: Fonts.pretendardSemiBold,
  },
  selectedText: { color: "#191D24" },
});
