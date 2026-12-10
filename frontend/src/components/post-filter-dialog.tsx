import Animated, { FadeIn, FadeOut } from "react-native-reanimated";
import ChevronDownIcon from "@/assets/icons/chevron-down.svg";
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
import { LocationSearchContent } from "@/components/location-search-sheet";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";
import { keywordConditionsApi } from "@/lib/keyword-conditions-api";
import {
  emptyPostFilters,
  hasPostFilters,
  MAX_FILTER_TERMS,
  normalizePostFilters,
  postFilterTimeError,
  uniquePhrases,
  type PostFilters,
} from "@/lib/post-filters";
import { postsApi, type Category, type LocationOption } from "@/lib/posts-api";

const sheetMaxWidth = 640;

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
  const { height, width } = useWindowDimensions();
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
  const [draft, setDraft] = useState(() =>
    normalizePostFilters({
      ...initial,
      q: null,
      title_terms: [],
      content_terms: [],
    }),
  );
  const [pendingDetail, setPendingDetail] = useState("");
  const [locationPageOpen, setLocationPageOpen] = useState(false);
  const [locationMotion] = useState(() => new NativeAnimated.Value(0));
  const locationClosing = useRef(false);
  useEffect(() => {
    if (!locationPageOpen) return;
    NativeAnimated.timing(locationMotion, {
      toValue: 1,
      duration: 220,
      useNativeDriver: true,
    }).start();
    return () => locationMotion.stopAnimation();
  }, [locationMotion, locationPageOpen]);
  const [locationOptions, setLocationOptions] = useState<
    LocationOption[] | null
  >(null);
  const [locationFailed, setLocationFailed] = useState(false);
  const [locationAttempt, setLocationAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [showSavedToast, setShowSavedToast] = useState(false);
  useEffect(() => {
    let active = true;
    void postsApi
      .locationOptions(locale)
      .then((options) => {
        if (active) {
          setLocationOptions(options);
          setLocationFailed(false);
        }
      })
      .catch(() => {
        if (active) setLocationFailed(true);
      });
    return () => {
      active = false;
    };
  }, [locale, locationAttempt]);
  useEffect(() => {
    if (!showSavedToast) return;
    const timeout = setTimeout(() => setShowSavedToast(false), 2400);
    return () => clearTimeout(timeout);
  }, [showSavedToast]);
  const [savedSignature, setSavedSignature] = useState("");
  const savingRef = useRef(false);
  const locationTerms = uniquePhrases([...draft.location_terms, pendingDetail]);
  const resolved = { ...draft, location_terms: locationTerms };
  const signature = JSON.stringify({ postType, filters: resolved });
  const saved = savedSignature === signature;
  const validate = () => {
    const timeError = postFilterTimeError(draft);
    if (timeError) {
      setError(t(timeError === "incomplete" ? "filters.timeIncomplete" : "filters.timeReversed"));
      return false;
    }
    if (
      draft.location_ids.length > MAX_FILTER_TERMS ||
      locationTerms.length > MAX_FILTER_TERMS
    ) {
      setError(t("filters.termLimit", { count: MAX_FILTER_TERMS }));
      return false;
    }
    setError("");
    return true;
  };
  const addLocationDetail = () => {
    if (!pendingDetail.trim() || !validate()) return;
    setDraft((current) => ({ ...current, location_terms: locationTerms }));
    setPendingDetail("");
  };
  const close = () => dismiss(onClose);
  const closeLocationPage = () => {
    if (locationClosing.current) return;
    locationClosing.current = true;
    Keyboard.dismiss();
    NativeAnimated.timing(locationMotion, {
      toValue: 0,
      duration: 220,
      useNativeDriver: true,
    }).start(({ finished }) => {
      locationClosing.current = false;
      if (finished) setLocationPageOpen(false);
    });
  };
  const back = () => (locationPageOpen ? closeLocationPage() : close());
  const selectLocation = (id: string | null) => {
    if (locationClosing.current) return;
    closeLocationPage();
    if (!id || draft.location_ids.includes(id)) return;
    if (draft.location_ids.length >= MAX_FILTER_TERMS) {
      setError(t("filters.termLimit", { count: MAX_FILTER_TERMS }));
      return;
    }
    setDraft((current) => ({
      ...current,
      location_ids: [...current.location_ids, id],
    }));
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
      onRequestClose={back}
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
          onAccessibilityEscape={back}
        >
          <View style={s.handle} accessible={false} />
          <View style={s.pageViewport}>
            <NativeAnimated.View
              style={[
                s.pageTrack,
                {
                  transform: [
                    {
                      translateX: locationMotion.interpolate({
                        inputRange: [0, 1],
                        outputRange: [0, -Math.min(width, sheetMaxWidth)],
                      }),
                    },
                  ],
                },
              ]}
            >
              <View
                style={s.page}
                pointerEvents={locationPageOpen ? "none" : "auto"}
                accessibilityElementsHidden={locationPageOpen}
                importantForAccessibility={
                  locationPageOpen ? "no-hide-descendants" : "auto"
                }
              >
                <View style={s.header}>
                  <Text style={s.title}>{t("home.filter")}</Text>
                  <View style={s.actions}>
                    <Pressable
                      disabled={saving}
                      accessibilityRole="button"
                      onPress={() => {
                        setDraft(emptyPostFilters());
                        setPendingDetail("");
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
                  <View style={s.section}>
                    <Text style={s.label}>{t("filters.location")}</Text>
                    <Pressable
                      accessibilityRole="button"
                      disabled={saving}
                      onPress={() => {
                        Keyboard.dismiss();
                        setLocationPageOpen(true);
                      }}
                      style={s.locationTrigger}
                    >
                      <Text style={s.locationTriggerText}>
                        {t("locations.select")}
                      </Text>
                      <ChevronDownIcon
                        width={16}
                        height={16}
                        color={Colors.primary}
                      />
                    </Pressable>
                    <View style={s.locationRow}>
                      <TextInput
                        value={pendingDetail}
                        onChangeText={setPendingDetail}
                        editable={!saving}
                        accessibilityLabel={t("filters.locationDetail")}
                        placeholder={t("locations.detailShort")}
                        placeholderTextColor="#777F7A"
                        maxLength={255}
                        autoCapitalize="none"
                        autoCorrect={false}
                        enterKeyHint="done"
                        onSubmitEditing={addLocationDetail}
                        style={s.locationInput}
                      />
                      <Pressable
                        disabled={saving || !pendingDetail.trim()}
                        accessibilityRole="button"
                        accessibilityLabel={t("filters.addPhraseFor", {
                          field: t("filters.locationDetail"),
                        })}
                        onPress={addLocationDetail}
                        style={[
                          s.addPhrase,
                          !pendingDetail.trim() && s.disabled,
                        ]}
                      >
                        <Text style={s.link}>{t("filters.add")}</Text>
                      </Pressable>
                    </View>
                    {draft.location_ids.length > 0 ||
                    draft.location_terms.length > 0 ? (
                      <View style={s.chips}>
                        {(["location_ids", "location_terms"] as const).flatMap(
                          (field) =>
                            draft[field].map((value) => {
                              const name =
                                field === "location_ids"
                                  ? (locationOptions?.find(
                                      (option) => option.id === value,
                                    )?.name ?? value)
                                  : value;
                              return (
                                <Pressable
                                  key={`${field}-${value}`}
                                  disabled={saving}
                                  accessibilityRole="button"
                                  accessibilityLabel={t(
                                    "filters.removePhrase",
                                    {
                                      phrase: name,
                                    },
                                  )}
                                  onPress={() =>
                                    setDraft((current) => ({
                                      ...current,
                                      [field]: current[field].filter(
                                        (term) => term !== value,
                                      ),
                                    }))
                                  }
                                  style={s.conditionChip}
                                >
                                  <Text style={s.conditionText}>{name}</Text>
                                  <XIcon
                                    width={14}
                                    height={14}
                                    color="#777777"
                                  />
                                </Pressable>
                              );
                            }),
                        )}
                      </View>
                    ) : null}
                  </View>
                  <View style={s.section}>
                    <View style={s.sectionHeader}>
                      <Text style={s.label}>{t("filters.time")}</Text>
                      {draft.event_start_at || draft.event_end_at ? (
                        <Pressable
                          accessibilityRole="button"
                          disabled={saving}
                          hitSlop={8}
                          onPress={() =>
                            setDraft((current) => ({
                              ...current,
                              event_start_at: null,
                              event_end_at: null,
                            }))
                          }
                        >
                          <Text style={s.link}>
                            {t("createPost.clearTime")}
                          </Text>
                        </Pressable>
                      ) : null}
                    </View>
                    {(["event_start_at", "event_end_at"] as const).map((field) => (
                      <View key={field} style={s.timeField}>
                        <Text style={s.hint}>
                          {t(field === "event_start_at" ? "createPost.startTime" : "createPost.endTime")}
                        </Text>
                        <DateTimeField
                          value={draft[field] ? new Date(draft[field]) : null}
                          disabled={saving}
                          label={t(field === "event_start_at" ? "createPost.startTime" : "createPost.endTime")}
                          onChange={(date) => {
                            setDraft((current) => ({ ...current, [field]: date.toISOString() }));
                            setError("");
                          }}
                        />
                      </View>
                    ))}
                    <Text style={s.hint}>{t("filters.timeHint")}</Text>
                  </View>
                </ScrollView>
                <View
                  style={[
                    s.footer,
                    { paddingBottom: Math.max(insets.bottom, 16) },
                  ]}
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
                        (saving || saved || !hasPostFilters(resolved)) &&
                          s.disabled,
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
                    style={[
                      s.toast,
                      { bottom: Math.max(insets.bottom, 16) + 78 },
                    ]}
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
              </View>
              {locationPageOpen ? (
                <View
                  style={[
                    s.page,
                    { paddingBottom: Math.max(insets.bottom, 12) },
                  ]}
                  accessibilityViewIsModal
                  onAccessibilityEscape={closeLocationPage}
                >
                  <LocationSearchContent
                    embedded
                    options={locationOptions}
                    failed={locationFailed}
                    onRetry={() => {
                      setLocationFailed(false);
                      setLocationAttempt((current) => current + 1);
                    }}
                    onSelect={selectLocation}
                    onClose={closeLocationPage}
                  />
                </View>
              ) : null}
            </NativeAnimated.View>
          </View>
        </NativeAnimated.View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const s = StyleSheet.create({
  overlay: { flex: 1, justifyContent: "flex-end", alignItems: "center" },
  dialog: {
    width: "100%",
    maxWidth: sheetMaxWidth,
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
  pageViewport: { flex: 1, overflow: "hidden" },
  pageTrack: { flex: 1, width: "200%", flexDirection: "row" },
  page: { width: "50%", flexShrink: 0, backgroundColor: "#FFFFFF" },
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
  timeField: { gap: 6 },
  locationRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  locationTrigger: {
    minHeight: 48,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: "#D6D6D6",
    borderRadius: 12,
  },
  locationTriggerText: {
    color: "#111111",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 15,
  },
  locationInput: {
    flex: 1,
    minWidth: 0,
    minHeight: 48,
    borderWidth: 1,
    borderColor: "#D6D6D6",
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    color: "#111111",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 15,
  },
  addPhrase: { minHeight: 44, paddingHorizontal: 10, justifyContent: "center" },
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
  chipText: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 14,
    color: "#444A52",
  },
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
