import { useRef, useState } from "react";
import {
  Modal,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
  type StyleProp,
  type TextInputProps,
  type TextStyle,
  type ViewStyle,
} from "react-native";
import ChevronDownIcon from "@/assets/icons/chevron-down.svg";
import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";

const domains = ["skku.edu", "g.skku.edu"] as const;
const menuWidth = 116;
const menuHeight = 90;

type Domain = (typeof domains)[number];
type SchoolEmail = { localPart: string; domain: Domain };

export const initialSchoolEmail: SchoolEmail = {
  localPart: "",
  domain: "skku.edu",
};

export function schoolEmailAddress({ localPart, domain }: SchoolEmail): string {
  const id = localPart.normalize("NFKC").trim();
  return id && !/[@\s]/.test(id) ? `${id}@${domain}` : "";
}

export default function SchoolEmailInput({
  value,
  onChange,
  disabled,
  accessibilityLabel,
  inputStyle,
  style,
  returnKeyType,
  onSubmitEditing,
}: {
  value: SchoolEmail;
  onChange: (value: SchoolEmail) => void;
  disabled: boolean;
  accessibilityLabel: string;
  inputStyle: StyleProp<TextStyle>;
  style?: StyleProp<ViewStyle>;
  returnKeyType?: TextInputProps["returnKeyType"];
  onSubmitEditing?: TextInputProps["onSubmitEditing"];
}) {
  const { t } = useLocale();
  const [focused, setFocused] = useState(false);
  const triggerRef = useRef<View>(null);
  const { width, height } = useWindowDimensions();
  const [menu, setMenu] = useState<{ left: number; top: number } | null>(null);
  const showOptions = menu !== null && !disabled;

  const openMenu = () => {
    triggerRef.current?.measureInWindow((x, y, triggerWidth, triggerHeight) => {
      const below = y + triggerHeight + 6;
      setMenu({
        left: Math.max(
          8,
          Math.min(x + triggerWidth - menuWidth, width - menuWidth - 8),
        ),
        top:
          below + menuHeight <= height - 8
            ? below
            : Math.max(8, y - menuHeight - 6),
      });
    });
  };

  const changeLocalPart = (raw: string) => {
    const match = /^([^@]+)@([^@]+)$/.exec(raw.normalize("NFKC").trim());
    const domain = domains.find(
      (option) => option === match?.[2].toLowerCase(),
    );
    onChange(
      domain && match
        ? { localPart: match[1], domain }
        : { ...value, localPart: raw },
    );
  };

  return (
    <View style={style}>
      <View style={styles.row}>
        <TextInput
          accessibilityLabel={accessibilityLabel}
          placeholder={t("auth.emailIdPlaceholder")}
          placeholderTextColor="#888D93"
          value={value.localPart}
          editable={!disabled}
          onChangeText={changeLocalPart}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="email-address"
          autoComplete="email"
          textContentType="username"
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          returnKeyType={returnKeyType}
          onSubmitEditing={onSubmitEditing}
          style={[inputStyle, styles.localPart, focused && styles.focused]}
        />
        <Text accessible={false} style={styles.separator}>
          @
        </Text>
        <Pressable
          ref={triggerRef}
          accessibilityRole="button"
          accessibilityLabel={`${t("auth.emailDomain")} · @${value.domain}`}
          accessibilityState={{ expanded: showOptions }}
          disabled={disabled}
          onPress={openMenu}
          style={styles.trigger}
        >
          <Text style={styles.domainText}>{value.domain}</Text>
          <ChevronDownIcon width={16} height={16} color={Colors.primary} />
        </Pressable>
      </View>
      {showOptions && menu ? (
        <Modal
          visible
          transparent
          animationType="none"
          statusBarTranslucent
          onRequestClose={() => setMenu(null)}
        >
          <View style={styles.overlay}>
            <Pressable
              style={StyleSheet.absoluteFill}
              accessibilityRole="button"
              accessibilityLabel={t("common.close")}
              onPress={() => setMenu(null)}
            />
            <View style={[styles.options, menu]} accessibilityViewIsModal>
              {domains.map((domain) => (
                <Pressable
                  key={domain}
                  accessibilityRole="button"
                  accessibilityState={{ selected: value.domain === domain }}
                  onPress={() => {
                    onChange({ ...value, domain });
                    setMenu(null);
                  }}
                  style={[
                    styles.option,
                    value.domain === domain && styles.selected,
                  ]}
                >
                  <Text style={styles.domainText}>{domain}</Text>
                </Pressable>
              ))}
            </View>
          </View>
        </Modal>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "stretch", gap: 8 },
  localPart: { flex: 1, minWidth: 0, paddingHorizontal: 12 },
  focused: { borderColor: Colors.primary },
  separator: {
    alignSelf: "center",
    color: "#55585D",
    fontFamily: Fonts.pretendardMedium,
    fontSize: 15,
  },
  trigger: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 4,
    width: menuWidth,
    paddingHorizontal: 10,
    borderWidth: 1,
    borderColor: "#D6D6D6",
    borderRadius: 14,
    backgroundColor: "#FFFFFF",
  },
  domainText: {
    color: "#111111",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 14,
  },
  overlay: { flex: 1 },
  options: {
    position: "absolute",
    width: menuWidth,
    borderWidth: 1,
    borderColor: "#D6D6D6",
    borderRadius: 12,
    backgroundColor: "#FFFFFF",
    overflow: "hidden",
  },
  option: { minHeight: 44, paddingHorizontal: 10, justifyContent: "center" },
  selected: { backgroundColor: Colors.softgreen },
});
