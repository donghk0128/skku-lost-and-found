import LogoIcon from "@/assets/icons/logo.svg";
import { useRef, useState } from "react";
import { useRouter } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import AppModal from "@/components/ui/Modal";
import NotificationPreferenceRow from "@/components/NotificationPreferenceRow";
import { AccountScreen } from "@/components/account-screen";
import { ProfileMenuItem } from "@/components/profile-menu";
import { Fonts } from "@/constants/theme";
import { useAuth } from "@/providers/AuthProvider";
import { useLocale } from "@/i18n/LocaleProvider";

export default function Account() {
  const { user, signOut } = useAuth();
  const { t } = useLocale();
  const router = useRouter();
  const [confirmLogout, setConfirmLogout] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  const logout = async () => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      await signOut();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.requestFailed"));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  const nickname = user?.nickname ?? "";

  return (
    <AccountScreen title={t("tabs.account")} tab>
      <View style={styles.profile}>
        <LogoIcon width={40} height={40} />
        <View style={styles.identity}>
          <Text style={styles.name}>{nickname}</Text>
          <Text selectable style={styles.email}>
            {user?.email}
          </Text>
        </View>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push("/profile-edit")}
          style={({ pressed }) => [
            styles.editButton,
            pressed && styles.pressedEdit,
          ]}
        >
          <Text style={styles.editLabel}>{t("account.editProfile")}</Text>
        </Pressable>
      </View>

      <View style={styles.sectionDivider} />
      <View style={styles.section}>
        <Text accessibilityRole="header" style={styles.heading}>
          {t("account.activitySection")}
        </Text>
        <View style={styles.menu}>
          <ProfileMenuItem
            label={t("account.myPosts")}
            ios="doc.text"
            material="article"
            onPress={() => router.push("/my-posts")}
          />
          <ProfileMenuItem
            label={t("account.favorites")}
            ios="heart"
            material="favorite"
            onPress={() => router.push("/favorites")}
          />
        </View>
      </View>

      <View style={styles.sectionDivider} />
      <View style={styles.section}>
        <Text accessibilityRole="header" style={styles.heading}>
          {t("account.settingsSection")}
        </Text>
        <View style={styles.menu}>
          <ProfileMenuItem
            label={t("account.changePassword")}
            ios="gearshape"
            material="settings"
            onPress={() => router.push("/password-change")}
          />
          <NotificationPreferenceRow />
          <ProfileMenuItem
            label={t("account.keywords")}
            ios="line.3.horizontal.decrease"
            material="tune"
            onPress={() => router.push("/keyword-conditions")}
          />
          <ProfileMenuItem
            label={t("account.logout")}
            ios="rectangle.portrait.and.arrow.right"
            material="logout"
            onPress={() => setConfirmLogout(true)}
            danger
          />
          <ProfileMenuItem
            label={t("account.withdraw")}
            ios="person.crop.circle.badge.minus"
            material="person_remove"
            onPress={() => router.push("/withdrawal")}
            danger
          />
        </View>
      </View>
      <AppModal
        visible={confirmLogout}
        title={t("account.logoutConfirm")}
        description={t("account.logoutDescription")}
        confirmLabel={busy ? t("account.processing") : t("account.logout")}
        loading={busy}
        errorMessage={error}
        onConfirm={() => void logout()}
        onClose={() => {
          setConfirmLogout(false);
          setError("");
        }}
      />
    </AccountScreen>
  );
}

const styles = StyleSheet.create({
  profile: {
    paddingTop: 4,
    paddingBottom: 8,
    flexDirection: "row",
    alignItems: "center",
    flexWrap: "wrap",
    gap: 12,
  },
  identity: { flexGrow: 1, flexShrink: 1, flexBasis: 105, gap: 5 },
  name: {
    color: "#000000",
    fontSize: 21,
    fontFamily: Fonts.pretendardSemiBold,
  },
  email: {
    color: "#000000",
    fontSize: 13,
    fontFamily: Fonts.pretendardRegular,
  },
  editButton: {
    minHeight: 44,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: "#D1D5DB",
    borderRadius: 8,
  },
  pressedEdit: { opacity: 0.6 },
  editLabel: {
    color: "#000000",
    fontSize: 13,
    fontFamily: Fonts.pretendardSemiBold,
  },
  section: { gap: 4, paddingTop: 0, paddingBottom: 0 },
  heading: {
    color: "#7B8593",
    fontSize: 14,
    fontFamily: Fonts.pretendardRegular,
  },
  menu: {},
  sectionDivider: {
    marginVertical: -4,
    height: 6,
    backgroundColor: "#F2F3F6",
    marginHorizontal: -24,
  },
});
