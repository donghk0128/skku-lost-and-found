import { useEffect, useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import XIcon from "@/assets/icons/x.svg";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";
import { postsApi, type LocationOption } from "@/lib/posts-api";

const normalize = (value: string) =>
  value.normalize("NFKC").toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

export default function LocationSearchInput({
  value,
  locationId,
  disabled,
  accessibilityLabel,
  onChange,
}: {
  value: string;
  locationId: string | null;
  disabled: boolean;
  accessibilityLabel: string;
  onChange: (text: string, locationId: string | null) => void;
}) {
  const { locale, t } = useLocale();
  const [options, setOptions] = useState<LocationOption[]>([]);
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    let active = true;
    void postsApi.locationOptions(locale).then((rows) => {
      if (active) setOptions(rows);
    }).catch(() => {});
    return () => { active = false; };
  }, [locale]);

  const selected = options.find((option) => option.id === locationId);
  const suggestions = useMemo(() => {
    const query = normalize(value);
    if (!focused || locationId || !query) return [];
    return options.filter((option) =>
      [option.name, ...option.aliases].some((name) => {
        const candidate = normalize(name);
        return candidate.includes(query) || query.includes(candidate);
      }),
    ).slice(0, 6);
  }, [focused, locationId, options, value]);

  return (
    <View style={styles.root}>
      {locationId ? (
        <View style={styles.chip}>
          <Text numberOfLines={1} style={styles.chipText}>
            {selected?.name ?? locationId}
          </Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("locations.clearSelection")}
            disabled={disabled}
            onPress={() => onChange(value, null)}
            style={styles.clear}
          >
            <XIcon width={13} height={13} color={Colors.primary} />
          </Pressable>
        </View>
      ) : null}
      <TextInput
        accessibilityLabel={accessibilityLabel}
        value={value}
        editable={!disabled}
        onFocus={() => setFocused(true)}
        onBlur={() => setTimeout(() => setFocused(false), 500)}
        onChangeText={(text) => onChange(text, locationId)}
        placeholder={locationId ? t("locations.detailPlaceholder") : t("locations.searchPlaceholder")}
        placeholderTextColor="#BDBDBD"
        maxLength={255}
        autoCapitalize="none"
        style={styles.input}
      />
      {suggestions.length ? (
        <View style={styles.suggestions}>
          {suggestions.map((option) => (
            <Pressable
              key={option.id}
              accessibilityRole="button"
              onPress={() => {
                onChange("", option.id);
                setFocused(false);
              }}
              style={styles.option}
            >
              <Text style={styles.optionName}>{option.name}</Text>
              <Text style={styles.optionMeta}>
                {[option.campus, option.building_number].filter(Boolean).join(" · ")}
              </Text>
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, minWidth: 0, gap: 6 },
  chip: {
    alignSelf: "flex-start",
    maxWidth: "100%",
    minHeight: 30,
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingLeft: 11,
    paddingRight: 5,
    borderRadius: 16,
    backgroundColor: Colors.softgreen,
  },
  chipText: { flexShrink: 1, color: Colors.primary, fontFamily: Fonts.pretendardMedium, fontSize: 12 },
  clear: { width: 28, height: 28, alignItems: "center", justifyContent: "center" },
  input: {
    minHeight: 48,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderWidth: 1,
    borderColor: "#D6D6D6",
    borderRadius: 12,
    color: "#111111",
    backgroundColor: "#FFFFFF",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 15,
  },
  suggestions: {
    borderWidth: 1,
    borderColor: "#DDE5DF",
    borderRadius: 10,
    backgroundColor: "white",
    overflow: "hidden",
  },
  option: { minHeight: 48, justifyContent: "center", paddingHorizontal: 12, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: "#E8ECE9" },
  optionName: { color: "#25332A", fontFamily: Fonts.pretendardMedium, fontSize: 14 },
  optionMeta: { color: "#8A958E", fontFamily: Fonts.pretendardRegular, fontSize: 11, marginTop: 2 },
});
