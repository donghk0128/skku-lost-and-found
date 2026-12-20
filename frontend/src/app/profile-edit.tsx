import ChevronLeftIcon from "@/assets/icons/chevron-left.svg";
import { Fonts } from "@/constants/theme";
import { useRef, useState } from "react";
import { useRouter } from "expo-router";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import {
  AccountButton,
  AccountError,
  AccountScreen,
} from "@/components/account-screen";
import { accountApi } from "@/lib/account-api";
import { useAuth } from "@/providers/AuthProvider";
import { useLocale } from "@/i18n/LocaleProvider";

export default function ProfileEdit() {
  const { user, updateUser } = useAuth();
  const { t } = useLocale();
  const router = useRouter();
  const [nickname, setNickname] = useState(user?.nickname ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  const back = () =>
    router.canGoBack() ? router.back() : router.replace("/(tabs)/account");
  const save = async () => {
    if (pending.current) return;
    const clean = nickname.normalize("NFKC").trim();
    if (Array.from(clean).length < 2 || Array.from(clean).length > 30) {
      setError(t("account.nicknameRule"));
      return;
    }
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      updateUser(await accountApi.updateProfile(clean));
      back();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.requestFailed"));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  return (
    <AccountScreen
      title={t("account.editProfile")}
      busy={busy}
      footer={
        <>
          <AccountButton
            label={busy ? t("account.processing") : t("account.save")}
            disabled={busy}
            onPress={() => void save()}
          />
        </>
      }
    >
      <View style={styles.field}>
        <Text style={styles.label}>{t("account.nickname")}</Text>
        <TextInput
          accessibilityLabel={t("account.nickname")}
          value={nickname}
          onChangeText={setNickname}
          editable={!busy}
          maxLength={30}
          autoCapitalize="none"
          autoCorrect={false}
          style={styles.input}
          returnKeyType="done"
          onSubmitEditing={() => void save()}
        />
        <Text style={styles.hint}>{t("account.nicknameRule")}</Text>
      </View>
      <Pressable
        accessibilityRole="button"
        disabled={busy}
        onPress={() => router.push("/password-change")}
        style={({ pressed }) => [
          styles.passwordRow,
          pressed && { opacity: 0.6 },
        ]}
      >
        <Text style={styles.passwordLabel}>{t("account.changePassword")}</Text>
        <View style={{ transform: [{ rotate: "180deg" }] }}>
          <ChevronLeftIcon width={20} height={20} color="#999999" />
        </View>
      </Pressable>
      <AccountError message={error} />
    </AccountScreen>
  );
}

const styles = StyleSheet.create({
  field: { gap: 12, paddingTop: 8 },
  label: {
    color: "#111111",
    fontSize: 15,
    fontFamily: Fonts.pretendardSemiBold,
  },
  input: {
    minHeight: 52,
    paddingHorizontal: 0,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: "#D8DCE0",
    color: "#111111",
    fontSize: 19,
    fontFamily: Fonts.pretendardRegular,
  },
  hint: {
    color: "#888888",
    fontSize: 13,
    lineHeight: 21,
    fontFamily: Fonts.pretendardRegular,
  },
  passwordRow: {
    marginTop: 16,
    minHeight: 60,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: "#EFEFEF",
  },
  passwordLabel: {
    color: "#111111",
    fontSize: 15,
    fontFamily: Fonts.pretendardRegular,
  },
});
