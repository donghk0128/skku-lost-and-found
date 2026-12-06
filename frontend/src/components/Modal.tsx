import type { ReactNode } from "react";
import {
  Modal as NativeModal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import { Colors, Fonts } from "@/constants/theme";
import { useLocale } from "@/i18n/LocaleProvider";

export type ModalProps = {
  visible: boolean;
  title: string;
  description?: string;
  descriptionMinLines?: number;
  /** Omit to render the dialog without an icon or its reserved space. */
  icon?: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  loading?: boolean;
  confirmDisabled?: boolean;
  errorMessage?: string;
  children?: ReactNode;
  cardHeight?: number;
  confirmTone?: "default" | "danger";
  onConfirm: () => void;
  onClose: () => void;
};

const descriptionLineHeight = 23;

type ModalCardProps = Omit<ModalProps, "visible">;

export default function Modal({ visible, ...cardProps }: ModalProps) {
  const { t } = useLocale();
  const { loading, cancelLabel, onClose } = cardProps;
  const requestClose = () => {
    if (!loading) onClose();
  };

  return (
    <NativeModal
      visible={visible}
      transparent
      animationType="fade"
      statusBarTranslucent
      onRequestClose={requestClose}
    >
      <View style={styles.overlay}>
        <Pressable
          style={StyleSheet.absoluteFill}
          accessibilityRole="button"
          accessibilityLabel={cancelLabel ?? t("common.cancel")}
          disabled={loading}
          onPress={requestClose}
        />
        <ModalCard {...cardProps} />
      </View>
    </NativeModal>
  );
}

export function ModalCard({
  title,
  description,
  descriptionMinLines = 0,
  icon,
  confirmLabel,
  cancelLabel,
  loading = false,
  confirmDisabled = false,
  errorMessage,
  children,
  cardHeight,
  confirmTone = "default",
  onConfirm,
  onClose,
}: ModalCardProps) {
  const { t } = useLocale();
  const cancelText = cancelLabel ?? t("common.cancel");
  const requestClose = () => {
    if (!loading) onClose();
  };

  const content = (
    <>
      {icon ? (
        <View
          style={styles.icon}
          accessibilityElementsHidden
          importantForAccessibility="no-hide-descendants"
        >
          {icon}
        </View>
      ) : null}
      <Text accessibilityRole="header" style={styles.title}>
        {title}
      </Text>
      {description ? (
        <Text
          style={[
            styles.description,
            descriptionMinLines > 0 && {
              minHeight: descriptionMinLines * descriptionLineHeight,
            },
          ]}
        >
          {description}
        </Text>
      ) : null}
      {children}
      {errorMessage ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {errorMessage}
        </Text>
      ) : null}
    </>
  );

  return (
    <View
      style={[
        styles.card,
        cardHeight !== undefined && {
          height: cardHeight,
          maxHeight: "100%",
          flexShrink: 1,
        },
      ]}
      accessibilityViewIsModal
      onAccessibilityEscape={requestClose}
    >
      {cardHeight === undefined ? (
        content
      ) : (
        <ScrollView
          style={styles.scrollBody}
          contentContainerStyle={styles.scrollContent}
        >
          {content}
        </ScrollView>
      )}
      <View style={styles.actions}>
        <Pressable
          accessibilityRole="button"
          disabled={loading}
          onPress={requestClose}
          style={({ pressed }) => [styles.button, pressed && styles.pressed]}
        >
          <Text style={styles.cancelText}>{cancelText}</Text>
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityState={{
            disabled: loading || confirmDisabled,
            busy: loading,
          }}
          disabled={loading || confirmDisabled}
          onPress={onConfirm}
          style={({ pressed }) => [
            styles.button,
            confirmTone === "danger" && styles.dangerButton,
            (loading || confirmDisabled) && styles.disabled,
            pressed &&
              (confirmTone === "danger"
                ? styles.dangerPressed
                : styles.pressed),
          ]}
        >
          <Text
            style={[
              styles.confirmText,
              confirmTone === "danger" && styles.dangerText,
            ]}
          >
            {confirmLabel}
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 20,
    backgroundColor: "rgba(0,0,0,0.55)",
  },
  card: {
    width: "100%",
    maxWidth: 400,
    padding: 24,
    borderRadius: 14,
    backgroundColor: "white",
    alignItems: "flex-start",
    gap: 14,
  },
  scrollBody: { flex: 1, alignSelf: "stretch" },
  scrollContent: { gap: 14 },
  icon: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: Colors.softgreen,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 2,
  },
  title: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 20,
    lineHeight: 28,
    color: "#111",
    textAlign: "left",
  },
  description: {
    fontFamily: Fonts.pretendardRegular,
    fontSize: 14,
    lineHeight: descriptionLineHeight,
    color: "#737E8D",
    textAlign: "left",
  },
  actions: {
    width: "100%",
    flexDirection: "row",
    justifyContent: "flex-end",
    gap: 12,
    marginTop: 4,
  },
  button: {
    minHeight: 44,
    minWidth: 64,
    paddingHorizontal: 10,
    paddingVertical: 10,
    alignItems: "center",
    justifyContent: "center",
    borderRadius: 8,
  },
  dangerButton: { backgroundColor: "#B54747", paddingHorizontal: 14 },
  dangerPressed: { backgroundColor: "#963838" },
  dangerText: { color: "#FFFFFF" },
  confirmText: {
    fontFamily: Fonts.pretendardSemiBold,
    fontSize: 15,
    color: Colors.primary,
  },
  cancelText: {
    fontFamily: Fonts.pretendardMedium,
    fontSize: 15,
    color: "#000000",
  },
  error: {
    color: "#B54747",
    fontFamily: Fonts.pretendardRegular,
    fontSize: 13,
    lineHeight: 20,
  },
  disabled: { opacity: 0.4 },
  pressed: { opacity: 0.6, backgroundColor: "#F5F6FA" },
});
