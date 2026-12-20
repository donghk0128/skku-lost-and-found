import { enablePush } from "@/lib/push-client";
import { invalidateQueries, queryCacheRevision } from "@/lib/query-cache";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useFocusEffect } from "expo-router";
import {
  ActivityIndicator,
  Alert,
  Linking,
  Platform,
  Switch,
  Pressable,
  SectionList,
  StyleSheet,
  Text,
  View,
} from "react-native";
import {
  AccountButton,
  AccountError,
  AccountScreen,
} from "@/components/account-screen";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";
import {
  keywordConditionsApi,
  type KeywordCondition,
} from "@/lib/keyword-conditions-api";
import { postsApi, type Category } from "@/lib/posts-api";

type PostType = "LOST" | "FOUND";
export default function KeywordConditionsScreen() {
  const { t } = useLocale();
  const [type, setType] = useState<PostType>("LOST");
  const [visited, setVisited] = useState<PostType[]>(["LOST"]);
  return (
    <AccountScreen title={t("account.keywords")} scroll={false}>
      <View accessibilityRole="tablist" style={styles.tabs}>
        {(["LOST", "FOUND"] as const).map((value) => (
          <Pressable
            key={value}
            accessibilityRole="tab"
            accessibilityState={{ selected: type === value }}
            onPress={() => {
              setVisited((current) =>
                current.includes(value) ? current : [...current, value],
              );
              setType(value);
            }}
            style={({ pressed }) => [
              styles.tab,
              type === value && styles.activeTab,
              pressed && { opacity: 0.6 },
            ]}
          >
            <Text
              style={[styles.tabText, type === value && styles.activeTabText]}
            >
              {t(value === "LOST" ? "account.lostPosts" : "account.foundPosts")}
            </Text>
          </Pressable>
        ))}
      </View>
      {visited.map((value) => (
        <View
          key={value}
          style={{ flex: 1, display: type === value ? "flex" : "none" }}
          accessibilityElementsHidden={type !== value}
          importantForAccessibility={
            type === value ? "auto" : "no-hide-descendants"
          }
        >
          <ConditionList type={value} active={type === value} />
        </View>
      ))}
    </AccountScreen>
  );
}

function ConditionList({ type, active }: { type: PostType; active: boolean }) {
  const { t, locale, categoryLabel } = useLocale();
  const [items, setItems] = useState<KeywordCondition[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const nextOffset = useRef(0);
  const lastLoad = useRef({ at: 0, revision: -1 });
  const [categories, setCategories] = useState<Category[]>([]);
  const [locationLabels, setLocationLabels] = useState<Record<string, string>>(
    {},
  );
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [mutating, setMutating] = useState<string | null>(null);
  const requests = useRef({ generation: 0, busy: false });
  useEffect(() => {
    let active = true;
    postsApi
      .categories()
      .then((rows) => {
        if (active) setCategories(rows);
      })
      .catch(() => undefined);
    void postsApi
      .locationOptions(locale)
      .then((rows) => {
        if (active)
          setLocationLabels(
            Object.fromEntries(rows.map((row) => [row.id, row.name])),
          );
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [locale]);
  const load = useCallback(
    async (offset: number, refresh = false) => {
      if (requests.current.busy && offset > 0) return;
      const generation =
        offset === 0
          ? ++requests.current.generation
          : requests.current.generation;
      requests.current.busy = true;
      setLoading(true);
      setRefreshing(refresh);
      setError("");
      try {
        if (refresh) invalidateQueries("keywords:");
        let cursor = offset;
        let more = false;
        const matches: KeywordCondition[] = [];
        do {
          const page = await keywordConditionsApi.list(cursor);
          if (generation !== requests.current.generation) return;
          cursor += page.items.length;
          more = page.items.length > 0 && cursor < page.total;
          matches.push(...page.items.filter((item) => item.post_type === type));
        } while (matches.length === 0 && more);
        setItems((current) =>
          offset === 0
            ? matches
            : [
                ...current,
                ...matches.filter(
                  (item) => !current.some((row) => row.id === item.id),
                ),
              ],
        );
        lastLoad.current = { at: Date.now(), revision: queryCacheRevision() };
        nextOffset.current = cursor;
        setHasMore(more);
      } catch (e) {
        if (generation === requests.current.generation)
          setError(e instanceof Error ? e.message : t("common.requestFailed"));
      } finally {
        if (generation === requests.current.generation) {
          requests.current.busy = false;
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [t, type],
  );
  useFocusEffect(
    useCallback(() => {
      if (!active) return;
      const state = requests.current;
      if (
        Date.now() - lastLoad.current.at >= 30000 ||
        lastLoad.current.revision !== queryCacheRevision()
      ) {
        void load(0);
      } else {
        setLoading(false);
        setRefreshing(false);
      }
      return () => {
        state.generation++;
        state.busy = false;
      };
    }, [load, active]),
  );

  async function toggle(item: KeywordCondition, enabled: boolean) {
    setMutating(item.id);
    setError("");
    try {
      if (enabled && Platform.OS !== "web") {
        const permission = await enablePush();
        if (permission !== "granted") {
          if (permission === "denied")
            Alert.alert(t("push.permissionTitle"), t("push.permissionDenied"), [
              { text: t("common.cancel"), style: "cancel" },
              {
                text: t("push.openSettings"),
                onPress: () => {
                  void Linking.openSettings();
                },
              },
            ]);
          else setError(t("push.unavailable"));
          return;
        }
      }
      const updated = await keywordConditionsApi.setNotification(
        item.id,
        enabled,
      );
      setItems((current) =>
        current.map((row) => (row.id === item.id ? updated : row)),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.requestFailed"));
    } finally {
      setMutating(null);
    }
  }

  async function remove(id: string) {
    setMutating(id);
    setError("");
    try {
      await keywordConditionsApi.remove(id);
      setItems((current) => current.filter((row) => row.id !== id));
      nextOffset.current = Math.max(0, nextOffset.current - 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.requestFailed"));
    } finally {
      setMutating(null);
    }
  }

  function confirmRemove(id: string) {
    if (Platform.OS === "web") {
      if (window.confirm(t("push.deleteConfirm"))) void remove(id);
    } else
      Alert.alert(t("push.delete"), t("push.deleteConfirm"), [
        { text: t("common.cancel"), style: "cancel" },
        {
          text: t("push.delete"),
          style: "destructive",
          onPress: () => {
            void remove(id);
          },
        },
      ]);
  }

  const sections = useMemo(() => {
    const groups = new Map<
      string,
      { key: string; date: Date; data: KeywordCondition[] }
    >();
    for (const item of items) {
      const date = new Date(item.created_at);
      const key = `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
      if (!groups.has(key)) groups.set(key, { key, date, data: [] });
      groups.get(key)!.data.push(item);
    }
    return Array.from(groups.values());
  }, [items]);
  const language = locale === "ko" ? "ko-KR" : "en-US";
  return (
    <SectionList
      style={styles.list}
      sections={sections}
      extraData={[locale, categories]}
      keyExtractor={(item) => item.id}
      showsVerticalScrollIndicator={false}
      stickySectionHeadersEnabled={false}
      contentContainerStyle={styles.content}
      renderSectionHeader={({ section }) => (
        <Text accessibilityRole="header" style={styles.date}>
          {section.date.toLocaleDateString(language, {
            year: "numeric",
            month: "long",
            day: "numeric",
          })}
        </Text>
      )}
      renderItem={({ item }) => {
        const filters = item.conditions;
        const category = categories.find(
          (row) => row.id === filters.category_id,
        );
        const chips = [
          ...(filters.q ? [`${t("filters.allText")}: ${filters.q}`] : []),
          ...(filters.category_id !== null
            ? [
                `${t("home.categoryFilter")}: ${category ? categoryLabel(category.code, category.name) : `#${filters.category_id}`}`,
              ]
            : []),
          ...(
            [
              ["title_terms", "filters.title"],
              ["content_terms", "filters.content"],
              ["location_terms", "filters.locationDetail"],
            ] as const
          ).flatMap(([field, label]) =>
            filters[field].map((value) => `${t(label)}: ${value}`),
          ),
          ...filters.location_ids.map(
            (id) => `${t("filters.location")}: ${locationLabels[id] ?? id}`,
          ),
          ...(filters.event_start_at && filters.event_end_at
            ? [
                `${t("filters.time")}: ${new Date(filters.event_start_at).toLocaleString(language)} ~ ${new Date(filters.event_end_at).toLocaleString(language)}`,
              ]
            : []),
        ];
        return (
          <View style={styles.conditionRow}>
            <Text style={styles.time}>
              {new Date(item.created_at).toLocaleTimeString(language, {
                hour: "2-digit",
                minute: "2-digit",
                hour12: false,
              })}
            </Text>
            <View style={styles.chips}>
              {chips.map((text, index) => (
                <View key={`${index}-${text}`} style={styles.chip}>
                  <Text style={styles.chipText}>{text}</Text>
                </View>
              ))}
            </View>
            <View style={styles.conditionActions}>
              <Text style={styles.hint}>{t("push.newPostAlerts")}</Text>
              <Switch
                value={item.notification_enabled}
                disabled={mutating !== null || loading}
                accessibilityLabel={t("push.newPostAlerts")}
                onValueChange={(enabled) => {
                  void toggle(item, enabled);
                }}
              />
              <Pressable
                accessibilityRole="button"
                disabled={mutating !== null || loading}
                onPress={() => confirmRemove(item.id)}
                style={styles.deleteButton}
              >
                <Text style={styles.deleteText}>{t("push.delete")}</Text>
              </Pressable>
            </View>
          </View>
        );
      }}
      refreshing={refreshing}
      onRefresh={() => void load(0, true)}
      onEndReached={() => {
        if (active && !loading && !error && hasMore)
          void load(nextOffset.current);
      }}
      onEndReachedThreshold={0.3}
      ListEmptyComponent={
        <View style={styles.empty}>
          {loading ? (
            <ActivityIndicator color={Colors.primary} />
          ) : !error ? (
            <Text style={styles.hint}>{t("filters.noSaved")}</Text>
          ) : null}
        </View>
      }
      ListFooterComponent={
        error || (loading && items.length > 0 && !refreshing) ? (
          <View style={styles.feedback}>
            {loading ? <ActivityIndicator color={Colors.primary} /> : null}
            <AccountError message={error} />
            {error ? (
              <AccountButton
                label={t("common.retry")}
                secondary
                onPress={() => void load(nextOffset.current)}
              />
            ) : null}
          </View>
        ) : null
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
  activeTab: { borderBottomColor: "#191D24" },
  tabText: {
    color: "#929BA7",
    fontSize: 16,
    fontFamily: Fonts.pretendardSemiBold,
  },
  activeTabText: { color: "#191D24" },
  list: { flex: 1 },
  content: { flexGrow: 1, paddingBottom: 28 },
  date: {
    paddingTop: 24,
    paddingBottom: 10,
    color: "#111111",
    fontSize: 14,
    fontFamily: Fonts.pretendardSemiBold,
  },
  conditionRow: {
    paddingVertical: 16,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: "#E9E9E9",
    gap: 10,
  },
  time: { color: "#999999", fontSize: 12, fontFamily: Fonts.pretendardRegular },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    maxWidth: "100%",
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: Colors.primary,
    backgroundColor: Colors.softgreen,
  },
  chipText: {
    color: "#333333",
    fontSize: 13,
    lineHeight: 20,
    fontFamily: Fonts.pretendardRegular,
  },
  empty: { minHeight: 130, alignItems: "center", justifyContent: "center" },
  hint: {
    color: "#888888",
    fontSize: 14,
    lineHeight: 22,
    fontFamily: Fonts.pretendardRegular,
  },
  conditionActions: { flexDirection: "row", alignItems: "center", gap: 12 },
  deleteButton: {
    marginLeft: "auto",
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 8,
  },
  deleteText: {
    color: "#B54747",
    fontSize: 13,
    fontFamily: Fonts.pretendardMedium,
  },
  feedback: { paddingVertical: 20, gap: 12 },
});
