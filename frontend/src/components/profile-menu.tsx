import ChevronLeftIcon from "@/assets/icons/chevron-left.svg";
import { SymbolView, type SymbolViewProps } from "expo-symbols";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { Fonts } from "@/constants/theme";

type CrossPlatformName = Extract<SymbolViewProps["name"], object>;
type MenuIcon = {
  ios: NonNullable<CrossPlatformName["ios"]>;
  material: NonNullable<CrossPlatformName["android"]>;
};

export function ProfileMenuIcon({
  ios,
  material,
  danger = false,
}: MenuIcon & { danger?: boolean }) {
  return (
    <View style={[styles.icon]} accessible={false}>
      <SymbolView
        name={{ ios, android: material, web: material }}
        size={23}
        tintColor={danger ? "#B54747" : "#000000"}
      />
    </View>
  );
}

export function ProfileMenuItem({
  label,
  onPress,
  danger = false,
  ...icon
}: MenuIcon & {
  label: string;
  onPress: () => void;
  danger?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={({ pressed }) => [
        profileMenuStyles.row,
        pressed && styles.pressed,
      ]}
    >
      <ProfileMenuIcon {...icon} danger={danger} />
      <Text style={[profileMenuStyles.label, danger && styles.dangerLabel]}>
        {label}
      </Text>
      <View style={{ transform: [{ rotate: "180deg" }] }}>
        <ChevronLeftIcon width={20} height={20} color="#777777" />
      </View>
    </Pressable>
  );
}

export const profileMenuStyles = StyleSheet.create({
  row: {
    minHeight: 52,
    paddingHorizontal: 0,
    paddingVertical: 6,
    flexDirection: "row",
    alignItems: "center",
    gap: 16,
  },
  label: {
    flex: 1,
    color: "#000000",
    fontSize: 16,
    fontFamily: Fonts.pretendardMedium,
  },
});

const styles = StyleSheet.create({
  icon: {
    width: 24,
    height: 24,
    alignItems: "center",
    justifyContent: "center",
  },
  pressed: { opacity: 0.55 },
  dangerLabel: { color: "#B54747" },
});
