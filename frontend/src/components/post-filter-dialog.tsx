import Animated, { FadeIn, FadeOut } from "react-native-reanimated";
import XIcon from "@/assets/icons/x.svg";
import { useEffect, useRef, useState } from "react";
import {
  Animated as NativeAnimated,
  useWindowDimensions,
  Keyboard,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import DateTimeField from "@/components/ui/date-time-field";
import LocationSearchInput from "@/components/location-search-input";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";
import { keywordConditionsApi } from "@/lib/keyword-conditions-api";
import {
  emptyPostFilters,
  hasPostFilters,
  MAX_FILTER_TERMS,
  normalizePostFilters,
  uniquePhrases,
  type PostFilters,
} from "@/lib/post-filters";
import { postsApi, type Category } from "@/lib/posts-api";

type TermKind = "title_terms" | "content_terms" | "location_terms";
type Kind = "q" | TermKind | "location_ids" | "event_at";
const kinds: Kind[] = [
  "q",
  "title_terms",
  "content_terms",
  "location_ids",
  "location_terms",
  "event_at",
];

const labels = {
  q: "filters.allText",
  title_terms: "filters.title",
  content_terms: "filters.content",
  location_ids: "filters.location",
  location_terms: "filters.locationDetail",
  event_at: "filters.eventAt",
} as const;
const blankPending = () => ({
  title_terms: "",
  content_terms: "",
  location_terms: "",
});

export default function PostFilterDialog({
  initial,
  categories,
  postType,
  onApply,
  onClose,
}: {
  initial: PostFilters;
  categories: Category[];
  postType: "LOST" | "FOUND";
  onApply: (filters: PostFilters) => void;
  onClose: () => void;
}) {
  const { t, categoryLabel, locale } = useLocale();
  const insets = useSafeAreaInsets();
  const { height } = useWindowDimensions();
  const [motion] = useState(() => new NativeAnimated.Value(0));
  const closing = useRef(false);
  useEffect(() => {
    const animation = NativeAnimated.timing(motion, {
      toValue: 1,
      duration: 260,
      useNativeDriver: true,
    });
    animation.start();
    return () => motion.stopAnimation();
  }, [motion]);
  const dismiss = (done: () => void) => {
    if (savingRef.current || closing.current) return;
    closing.current = true;
    Keyboard.dismiss();
    NativeAnimated.timing(motion, {
      toValue: 0,
      duration: 220,
      useNativeDriver: true,
    }).start(({ finished }) => {
      if (finished) done();
      else closing.current = false;
    });
  };
  const [draft, setDraft] = useState(() => normalizePostFilters(initial));
  const [activeKind, setActiveKind] = useState<Kind>("title_terms");
  const [pendingQuery, setPendingQuery] = useState("");
  const [pendingLocation, setPendingLocation] = useState("");
  const [locationLabels, setLocationLabels] = useState<Record<string, string>>({});
  const [pending, setPending] = useState(blankPending);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [showSavedToast, setShowSavedToast] = useState(false);
  useEffect(() => {
    let active = true;
    void postsApi.locationOptions(locale).then((options) => {
      if (active) setLocationLabels(Object.fromEntries(options.map((option) => [option.id, option.name])));
    }).catch(() => {});
    return () => { active = false; };
  }, [locale]);
  useEffect(() => {
    if (!showSavedToast) return;
    const timeout = setTimeout(() => setShowSavedToast(false), 2400);
    return () => clearTimeout(timeout);
  }, [showSavedToast]);
  const [savedSignature, setSavedSignature] = useState("");
  const savingRef = useRef(false);
  // Include an unfinished input when applying/saving; never silently drop it.
  const resolved = normalizePostFilters({
    ...draft,
    q: pendingQuery.trim() || draft.q,
    title_terms: [...draft.title_terms, pending.title_terms],
    content_terms: [...draft.content_terms, pending.content_terms],
    location_terms: [...draft.location_terms, pending.location_terms],
  });
  const signature = JSON.stringify({ postType, resolved });
  const saved = savedSignature === signature;
  const validate = () => {
    if (
      [
        resolved.title_terms,
        resolved.content_terms,
        resolved.location_ids,
        resolved.location_terms,
      ].some((terms) => terms.length > MAX_FILTER_TERMS)
    ) {
      setError(t("filters.termLimit", { count: MAX_FILTER_TERMS }));
      return false;
    }
    setError("");
    return true;
  };
  const close = () => dismiss(onClose);
  const removeSection = (kind: Kind) => {
    if (kind === "q" || kind === "event_at")
      setDraft((current) => ({ ...current, [kind]: null }));
    else if (kind === "location_ids") {
      setDraft((current) => ({ ...current, location_ids: [] }));
      setPendingLocation("");
    } else {
      setDraft((current) => ({ ...current, [kind]: [] }));
      setPending((current) => ({ ...current, [kind]: "" }));
    }
  };
  const addTerm = (kind: TermKind) => {
    if (!pending[kind].trim()) return;
    const terms = uniquePhrases([...draft[kind], pending[kind]]);
    if (terms.length > MAX_FILTER_TERMS) {
      setError(t("filters.termLimit", { count: MAX_FILTER_TERMS }));
      return;
    }
    setDraft((current) => ({ ...current, [kind]: terms }));
    setPending((current) => ({ ...current, [kind]: "" }));
    setError("");
  };
  const save = async () => {
    if (savingRef.current || saved || !hasPostFilters(resolved) || !validate())
      return;
    Keyboard.dismiss();
    savingRef.current = true;
    setSaving(true);
    try {
      await keywordConditionsApi.save(postType, resolved);
      setSavedSignature(signature);
      setShowSavedToast(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.requestFailed"));
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  };
  return (
    <Modal
      visible
      transparent
      animationType="none"
      statusBarTranslucent
      onRequestClose={close}
    >
      <KeyboardAvoidingView
        style={[s.overlay, { paddingTop: insets.top + 12 }]}
        behavior={Platform.OS === "ios" ? "padding" : "height"}
      >
        <NativeAnimated.View
          pointerEvents="none"
          style={[
            StyleSheet.absoluteFill,
            { backgroundColor: "rgba(0,0,0,0.35)", opacity: motion },
          ]}
        />
        <Pressable
          style={StyleSheet.absoluteFill}
          accessibilityRole="button"
          accessibilityLabel={t("common.cancel")}
          onPress={close}
        />
        <NativeAnimated.View
          style={[
            s.dialog,
            {
              transform: [
                {
                  translateY: motion.interpolate({
                    inputRange: [0, 1],
                    outputRange: [height, 0],
                  }),
                },
              ],
            },
          ]}
          accessibilityViewIsModal
          onAccessibilityEscape={close}
        >
          <View style={s.handle} accessible={false} />
          <View style={s.header}>
            <Text style={s.title}>{t("home.filter")}</Text>
            <View style={s.actions}>
              <Pressable
                disabled={saving}
                accessibilityRole="button"
                onPress={() => {
                  setDraft(emptyPostFilters());
                  setPendingQuery("");
                  setPending(blankPending());
                  setError("");
                }}
                style={s.smallButton}
              >
                <Text style={s.resetText}>{t("filters.reset")}</Text>
              </Pressable>
              <Pressable
                disabled={saving}
                accessibilityRole="button"
                accessibilityLabel={t("common.cancel")}
                onPress={close}
                style={s.smallButton}
              >
                <XIcon width={28} height={28} color="#111111" />
              </Pressable>
            </View>
          </View>
          <ScrollView
            style={s.scroll}
            showsVerticalScrollIndicator={false}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={s.content}
          >
            <View style={s.section}>
              <Text style={s.label}>{t("home.categoryFilter")}</Text>
              <View style={s.chips}>
                {[
                  { id: null, code: "", name: t("home.allCategories") },
                  ...categories,
                ].map((category) => (
                  <Pressable
                    key={String(category.id)}
                    accessibilityRole="button"
                    disabled={saving}
                    accessibilityState={{
                      selected: draft.category_id === category.id,
                    }}
                    onPress={() =>
                      setDraft((current) => ({
                        ...current,
                        category_id: category.id,
                      }))
                    }
                    style={[
                      s.chip,
                      draft.category_id === category.id &&
                        s.selectedCategoryChip,
                    ]}
                  >
                    <Text
                      style={[
                        s.chipText,
                        draft.category_id === category.id &&
                          s.selectedCategoryText,
                      ]}
                    >
                      {category.id === null
                        ? category.name
                        : categoryLabel(category.code, category.name)}
                    </Text>
                  </Pressable>
                ))}
              </View>
            </View>
            <View style={[s.section, s.detailsSection]}>
              <Text style={s.label}>{t("filters.details")}</Text>
              <View style={s.chips}>
                {kinds.flatMap((kind) => {
                  const values =
                    kind === "q"
                      ? draft.q
                        ? [draft.q]
                        : []
                      : kind === "event_at"
                        ? draft.event_at
                          ? [
                              new Date(draft.event_at).toLocaleString(
                                locale === "ko" ? "ko-KR" : "en-US",
                              ),
                            ]
                          : []
                        : draft[kind];
                  return values.map((value) => (
                    <Pressable
                      key={`${kind}-${value}`}
                      disabled={saving}
                      accessibilityRole="button"
                      accessibilityLabel={t("filters.removePhrase", {
                        phrase: `${t(labels[kind])}: ${value}`,
                      })}
                      onPress={() => {
                        if (kind === "q" || kind === "event_at")
                          removeSection(kind);
                        else
                          setDraft((current) => ({
                            ...current,
                            [kind]: current[kind].filter(
                              (term) => term !== value,
                            ),
                          }));
                      }}
                      style={s.conditionChip}
                    >
                      <Text style={s.conditionText}>
                        {t(labels[kind])}: {kind === "location_ids" ? (locationLabels[value] ?? value) : value}
                      </Text>
                      <XIcon width={14} height={14} color="#777777" />
                    </Pressable>
                  ));
                })}
              </View>
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={s.conditionTabs}
              >
                <View accessibilityRole="tablist" style={s.conditionTabs}>
                  {kinds.map((kind) => (
                    <Pressable
                      key={kind}
                      disabled={saving}
                      accessibilityRole="tab"
                      accessibilityState={{ selected: activeKind === kind }}
                      onPress={() => setActiveKind(kind)}
                      style={[
                        s.conditionTab,
                        activeKind === kind && s.activeTab,
                      ]}
                    >
                      <Text
                        style={[
                          s.tabText,
                          activeKind === kind && s.activeTabText,
                        ]}
                      >
                        {t(labels[kind])}
                      </Text>
                    </Pressable>
                  ))}
                </View>
              </ScrollView>
              {activeKind === "event_at" ? (
                <>
                  <DateTimeField
                    value={draft.event_at ? new Date(draft.event_at) : null}
                    disabled={saving}
                    label={t("filters.eventAt")}
                    onChange={(date) =>
                      setDraft((current) => ({
                        ...current,
                        event_at: date.toISOString(),
                      }))
                    }
                  />
                  <Text style={s.hint}>{t("filters.timeHint")}</Text>
                </>
              ) : activeKind === "location_ids" ? (
                <LocationSearchInput
                  value={pendingLocation}
                  locationId={null}
                  disabled={saving}
                  accessibilityLabel={t("locations.searchPlaceholder")}
                  onChange={(text, locationId) => {
                    setPendingLocation(text);
                    if (!locationId) return;
                    setDraft((current) => ({
                      ...current,
                      location_ids: [...new Set([...current.location_ids, locationId])],
                    }));
                    setPendingLocation("");
                  }}
                />
              ) : (
                <View style={s.termRow}>
                  <TextInput
                    value={
                      activeKind === "q" ? pendingQuery : pending[activeKind]
                    }
                    onChangeText={(value) =>
                      activeKind === "q"
                        ? setPendingQuery(value)
                        : setPending((current) => ({
                            ...current,
                            [activeKind]: value,
                          }))
                    }
                    editable={!saving}
                    accessibilityLabel={t("filters.phraseFor", {
                      field: t(labels[activeKind]),
                    })}
                    maxLength={activeKind === "location_terms" ? 255 : 100}
                    autoCapitalize="none"
                    autoCorrect={false}
                    placeholder={t("filters.phrasePlaceholder")}
                    placeholderTextColor="#929B97"
                    style={[s.input, { flex: 1 }]}
                    returnKeyType="done"
                    onSubmitEditing={() => {
                      if (activeKind === "q") {
                        if (pendingQuery.trim()) {
                          setDraft((current) => ({
                            ...current,
                            q: pendingQuery.trim(),
                          }));
                          setPendingQuery("");
                        }
                      } else addTerm(activeKind);
                    }}
                  />
                  <Pressable
                    disabled={
                      saving ||
                      !(
                        activeKind === "q" ? pendingQuery : pending[activeKind]
                      ).trim()
                    }
                    accessibilityRole="button"
                    accessibilityLabel={t("filters.addPhraseFor", {
                      field: t(labels[activeKind]),
                    })}
                    onPress={() => {
                      if (activeKind === "q") {
                        setDraft((current) => ({
                          ...current,
                          q: pendingQuery.trim(),
                        }));
                        setPendingQuery("");
                      } else addTerm(activeKind);
                    }}
                    style={s.addPhrase}
                  >
                    <Text style={s.link}>{t("filters.add")}</Text>
                  </Pressable>
                </View>
              )}
            </View>
          </ScrollView>
          <View
            style={[s.footer, { paddingBottom: Math.max(insets.bottom, 16) }]}
          >
            {error ? (
              <Text accessibilityRole="alert" style={s.error}>
                {error}
              </Text>
            ) : null}
            <View style={s.footerButtons}>
              <Pressable
                accessibilityRole="button"
                disabled={saving || saved || !hasPostFilters(resolved)}
                onPress={() => void save()}
                style={[
                  s.save,
                  (saving || saved || !hasPostFilters(resolved)) && s.disabled,
                ]}
              >
                <Text style={s.saveText}>
                  {saving ? t("common.loading") : t("filters.saveShort")}
                </Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                disabled={saving}
                onPress={() => {
                  if (validate()) dismiss(() => onApply(resolved));
                }}
                style={s.apply}
              >
                <Text style={s.applyText}>{t("filters.apply")}</Text>
              </Pressable>
            </View>
          </View>
          {showSavedToast ? (
            <Animated.View
              entering={FadeIn.duration(180)}
              exiting={FadeOut.duration(180)}
              pointerEvents="none"
              style={[s.toast, { bottom: Math.max(insets.bottom, 16) + 78 }]}
            >
              <Text
                accessibilityRole="alert"
                accessibilityLiveRegion="polite"
                style={s.toastText}
              >
                {t("filters.saved")}
              </Text>
            </Animated.View>
          ) : null}
        </NativeAnimated.View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const s = StyleSheet.create({
  overlay: { flex: 1, justifyContent: "flex-end", alignItems: "center" },
  dialog: {
    width: "100%",
    maxWidth: 640,
    height: "92%",
    backgroundColor: "white",
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    overflow: "hidden",
    flexShrink: 1,
  },
  handle: {
    width: 40,
    height: 4,
    borderRadius: 2,
    backgroundColor: "#D4D8DC",
    alignSelf: "center",
    marginTop: 10,
  },
  scroll: { flex: 1 },
  header: {
    paddingHorizontal: 24,
    paddingTop: 20,
    paddingBottom: 16,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  title: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 23,
    color: "#111111",
  },
  actions: { flexDirection: "row", alignItems: "center", gap: 10 },
  smallButton: {
    minWidth: 36,
    minHeight: 36,
    alignItems: "center",
    justifyContent: "center",
  },
  content: {
    paddingHorizontal: 24,
    paddingTop: 12,
    paddingBottom: 24,
    gap: 24,
  },
  hint: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 14,
    lineHeight: 22,
    color: "#7B8087",
  },
  section: { gap: 12 },
  detailsSection: { marginTop: 16 },
  conditionChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    maxWidth: "100%",
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: Colors.primary,
    backgroundColor: Colors.softgreen,
  },
  conditionText: {
    flexShrink: 1,
    fontSize: 13,
    lineHeight: 20,
    color: "#333333",
    fontFamily: Fonts.pretendardRegular,
  },
  conditionTabs: { flexDirection: "row", gap: 18 },
  conditionTab: {
    minHeight: 44,
    justifyContent: "center",
    paddingBottom: 4,
    borderBottomWidth: 2,
    borderBottomColor: "transparent",
  },
  activeTab: { borderBottomColor: "#111111" },
  tabText: {
    fontSize: 14,
    color: "#929BA7",
    fontFamily: Fonts.pretendardSemiBold,
  },
  activeTabText: { color: "#111111" },
  sectionHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  label: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 16,
    color: "#111111",
  },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    minHeight: 40,
    justifyContent: "center",
    paddingVertical: 9,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: "#F4F5F6",
    backgroundColor: "#F4F5F6",
    borderRadius: 22,
  },
  selectedCategoryChip: { backgroundColor: "#000000", borderColor: "#000000" },
  selectedCategoryText: { color: "#FFFFFF" },
  selectedChip: { backgroundColor: "#ECEEF0", borderColor: "#ECEEF0" },
  chipText: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 14,
    color: "#444A52",
  },
  input: {
    minHeight: 48,
    minWidth: 0,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: "#E2E5E9",
    borderRadius: 10,
    color: "#111111",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 15,
  },
  termRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  addPhrase: { minHeight: 44, paddingHorizontal: 12, justifyContent: "center" },
  resetText: {
    color: Colors.primary,
    fontFamily: Fonts.pretendardMedium,
    fontSize: 15,
  },
  link: {
    color: Colors.primary,
    fontFamily: Fonts.pretendardMedium,
    fontSize: 13,
  },
  remove: { fontSize: 22, color: "#8A9690" },
  addCondition: {
    minHeight: 48,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#F5F6F7",
    borderRadius: 12,
  },
  menu: {
    borderWidth: 1,
    borderColor: "#E1E7E3",
    borderRadius: 12,
    padding: 6,
  },
  menuItem: { minHeight: 44, justifyContent: "center", paddingHorizontal: 12 },
  disabled: { opacity: 0.4 },
  footer: {
    paddingHorizontal: 24,
    paddingTop: 16,
    paddingBottom: 16,
    gap: 10,
    borderTopWidth: 1,
    borderColor: "#EEF1EF",
  },
  footerButtons: { flexDirection: "row", gap: 10, justifyContent: "flex-end" },
  save: {
    flex: 1,
    minHeight: 52,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#D8DCE0",
    backgroundColor: "white",
    alignItems: "center",
    justifyContent: "center",
    padding: 10,
  },
  saveText: {
    color: "#222222",
    fontFamily: Fonts.pretendardMedium,
    fontSize: 14,
    textAlign: "center",
  },
  apply: {
    flex: 1.2,
    minHeight: 52,
    borderRadius: 12,
    backgroundColor: Colors.primary,
    alignItems: "center",
    justifyContent: "center",
    padding: 10,
  },
  applyText: {
    color: "white",
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 15,
  },
  error: {
    color: "#B54747",
    fontSize: 12,
    fontFamily: Fonts.pretendardRegular,
  },
  toast: {
    position: "absolute",
    alignSelf: "center",
    maxWidth: "88%",
    paddingHorizontal: 20,
    paddingVertical: 13,
    borderRadius: 12,
    backgroundColor: "#24282B",
  },
  toastText: {
    color: "white",
    fontSize: 14,
    lineHeight: 21,
    textAlign: "center",
    fontFamily: Fonts.pretendardMedium,
  },
});
