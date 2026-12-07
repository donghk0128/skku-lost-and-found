import { useEffect, useRef, useState } from "react";
import {
  Animated,
  Keyboard,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import ChevronLeftIcon from "@/assets/icons/chevron-left.svg";
import SearchIcon from "@/assets/icons/search.svg";
import XIcon from "@/assets/icons/x.svg";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";
import type { LocationOption } from "@/lib/posts-api";

const normalize = (value: string) =>
  value
    .normalize("NFKC")
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, "");

const campusTabs = [
  { campus: "all", title: "locations.allCampuses" },
  { campus: "HSSC", title: "locations.humanitiesTab" },
  { campus: "NSC", title: "locations.scienceTab" },
] as const;

type CampusTab = (typeof campusTabs)[number]["campus"];

type LocationSearchProps = {
  locationId?: string | null;
  options: LocationOption[] | null;
  failed: boolean;
  onRetry: () => void;
  onSelect: (id: string | null) => void;
  onClose: () => void;
};

export default function LocationSearchSheet({
  onClose,
  onSelect,
  ...search
}: LocationSearchProps) {
  const { t } = useLocale();
  const insets = useSafeAreaInsets();
  const { height } = useWindowDimensions();
  const [motion] = useState(() => new Animated.Value(0));
  const closing = useRef(false);

  useEffect(() => {
    Animated.timing(motion, {
      toValue: 1,
      duration: 260,
      useNativeDriver: true,
    }).start();
    return () => motion.stopAnimation();
  }, [motion]);

  const dismiss = (done: () => void) => {
    if (closing.current) return;
    closing.current = true;
    Keyboard.dismiss();
    Animated.timing(motion, {
      toValue: 0,
      duration: 220,
      useNativeDriver: true,
    }).start(({ finished }) => {
      if (finished) done();
      else closing.current = false;
    });
  };
  const close = () => dismiss(onClose);
  const select = (id: string | null) =>
    dismiss(() => {
      onSelect(id);
      onClose();
    });

  return (
    <Modal
      visible
      transparent
      statusBarTranslucent
      animationType="none"
      onRequestClose={close}
    >
      <KeyboardAvoidingView
        style={[styles.sheetOverlay, { paddingTop: insets.top + 12 }]}
        behavior={Platform.OS === "ios" ? "padding" : "height"}
      >
        <Animated.View
          pointerEvents="none"
          style={[
            StyleSheet.absoluteFill,
            styles.backdrop,
            { opacity: motion },
          ]}
        />
        <Pressable
          style={StyleSheet.absoluteFill}
          accessibilityRole="button"
          accessibilityLabel={t("common.close")}
          onPress={close}
        />
        <Animated.View
          style={[
            styles.sheet,
            {
              paddingBottom: Math.max(insets.bottom, 12),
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
          <View style={styles.sheetHandle} accessible={false} />
          <LocationSearchContent
            {...search}
            onSelect={select}
            onClose={close}
          />
        </Animated.View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

export function LocationSearchContent({
  locationId,
  options,
  failed,
  onRetry,
  onSelect,
  onClose,
  embedded = false,
}: LocationSearchProps & { embedded?: boolean }) {
  const { t } = useLocale();
  const [query, setQuery] = useState("");
  const [activeCampus, setActiveCampus] = useState<CampusTab>("all");
  const term = normalize(query);
  const matches = options?.filter((option) => {
    if (activeCampus !== "all" && option.campus !== activeCampus) return false;
    return (
      !term ||
      [option.name, ...option.aliases, option.building_number ?? ""].some(
        (label) => normalize(label).includes(term),
      )
    );
  });

  return (
    <View style={styles.searchContent}>
      <View style={[styles.sheetHeader, embedded && styles.backHeader]}>
        {embedded ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("common.back")}
            onPress={onClose}
            style={styles.backButton}
          >
            <ChevronLeftIcon width={24} height={24} color="#111111" />
          </Pressable>
        ) : null}
        <Text accessibilityRole="header" style={styles.sheetTitle}>
          {t("locations.sheetTitle")}
        </Text>
        {!embedded ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("common.close")}
            onPress={onClose}
            style={styles.sheetClose}
          >
            <XIcon width={24} height={24} color="#111111" />
          </Pressable>
        ) : null}
      </View>
      <View style={styles.sheetSearch}>
        <TextInput
          accessibilityLabel={t("locations.searchPlaceholder")}
          placeholder={t("locations.searchPlaceholder")}
          placeholderTextColor="#777F7A"
          value={query}
          onChangeText={setQuery}
          autoCapitalize="none"
          autoCorrect={false}
          style={styles.sheetSearchInput}
        />
        <SearchIcon width={20} height={20} color="#25332A" />
      </View>
      <View accessibilityRole="tablist" style={styles.campusTabs}>
        {campusTabs.map(({ campus, title }) => (
          <Pressable
            key={campus}
            accessibilityRole="tab"
            accessibilityState={{ selected: activeCampus === campus }}
            onPress={() => setActiveCampus(campus)}
            style={[
              styles.campusTab,
              activeCampus === campus && styles.campusTabActive,
            ]}
          >
            <Text
              style={[
                styles.campusTabLabel,
                activeCampus === campus && styles.campusTabLabelActive,
              ]}
            >
              {t(title)}
            </Text>
          </Pressable>
        ))}
      </View>
      <ScrollView
        key={activeCampus}
        style={styles.sheetList}
        contentContainerStyle={styles.sheetListContent}
        keyboardShouldPersistTaps="handled"
      >
        {locationId ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => onSelect(null)}
            style={styles.option}
          >
            <Text style={styles.optionName}>
              {t("locations.clearSelection")}
            </Text>
          </Pressable>
        ) : null}
        {matches?.map((option) => (
          <Pressable
            key={option.id}
            accessibilityRole="button"
            accessibilityState={{ selected: option.id === locationId }}
            onPress={() => onSelect(option.id)}
            style={[
              styles.option,
              option.id === locationId && styles.selectedOption,
            ]}
          >
            <Text style={styles.optionName}>{option.name}</Text>
            {option.building_number ? (
              <Text style={styles.optionMeta}>{option.building_number}</Text>
            ) : null}
          </Pressable>
        ))}
        {failed ? (
          <Pressable
            accessibilityRole="button"
            onPress={onRetry}
            style={styles.option}
          >
            <Text style={styles.optionName}>{t("common.retry")}</Text>
          </Pressable>
        ) : !matches?.length ? (
          <Text style={styles.optionMessage}>
            {t(options ? "locations.noMatches" : "common.loading")}
          </Text>
        ) : null}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  sheetOverlay: {
    flex: 1,
    justifyContent: "flex-end",
    alignItems: "center",
  },
  backdrop: { backgroundColor: "rgba(0,0,0,0.35)" },
  sheet: {
    width: "100%",
    maxWidth: 640,
    height: "92%",
    flexShrink: 1,
    backgroundColor: "#FFFFFF",
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
  },
  sheetHandle: {
    alignSelf: "center",
    width: 40,
    height: 4,
    marginTop: 10,
    borderRadius: 2,
    backgroundColor: "#D4D8DC",
  },
  sheetHeader: {
    paddingHorizontal: 24,
    paddingTop: 16,
    paddingBottom: 12,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  searchContent: { flex: 1 },
  backHeader: { justifyContent: "flex-start", gap: 8, paddingStart: 16 },
  backButton: {
    width: 36,
    height: 44,
    justifyContent: "center",
    alignItems: "center",
  },
  sheetTitle: {
    color: "#111111",
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 23,
  },
  sheetClose: {
    width: 44,
    height: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  sheetSearch: {
    marginHorizontal: 24,
    marginBottom: 12,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: "#DDE1E4",
    borderRadius: 24,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  sheetSearchInput: {
    flex: 1,
    minHeight: 46,
    paddingVertical: 8,
    color: "#111111",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 15,
  },
  sheetList: { flex: 1 },
  sheetListContent: { paddingHorizontal: 24 },
  selectedOption: { backgroundColor: Colors.softgreen },
  optionMessage: {
    padding: 12,
    color: "#637069",
    fontFamily: Fonts.pretendardRegular,
  },
  campusTabs: {
    flexDirection: "row",
    marginHorizontal: 24,
    marginBottom: 8,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: "#DDE1E4",
  },
  campusTab: {
    flex: 1,
    minHeight: 42,
    alignItems: "center",
    justifyContent: "center",
    borderBottomWidth: 2,
    borderBottomColor: "transparent",
  },
  campusTabActive: { borderBottomColor: Colors.primary },
  campusTabLabel: {
    color: "#637069",
    fontFamily: Fonts.pretendardMedium,
    fontSize: 14,
  },
  campusTabLabelActive: {
    color: Colors.primary,
    fontFamily: Fonts.pretendardSemiBold,
  },
  option: {
    minHeight: 56,
    justifyContent: "center",
    paddingHorizontal: 8,
    paddingVertical: 10,
    borderRadius: 8,
  },
  optionName: {
    color: "#111111",
    fontFamily: Fonts.pretendardMedium,
    fontSize: 17,
  },
  optionMeta: {
    color: "#637069",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 13,
    marginTop: 2,
  },
});
