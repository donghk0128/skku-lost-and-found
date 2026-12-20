import { useCallback, useEffect, useRef, useState } from "react";
import { useFocusEffect } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import Animated, { FadeIn, FadeOut } from "react-native-reanimated";
import { accountApi } from "@/lib/account-api";
import Svg, { Path } from "react-native-svg";
import { useLocale } from "@/i18n/LocaleProvider";
import { Fonts } from "@/constants/theme";

export default function PostFavoriteButton({ postId }: { postId: string }) {
  const { t } = useLocale();
  const [saved, setSaved] = useState(false);
  const [toast, setToast] = useState<{ message: string } | null>(null);
  const savedRef = useRef(false);
  const pending = useRef(false);
  const active = useRef(false);
  const generation = useRef(0);
  const mutation = useRef(0);

  useEffect(() => {
    if (!toast) return;
    const timeout = setTimeout(() => setToast(null), 2800);
    return () => clearTimeout(timeout);
  }, [toast]);

  const reload = useCallback(async () => {
    if (pending.current) return;
    const version = generation.current;
    const revision = mutation.current;
    try {
      const result = await accountApi.favoriteState(postId);
      // A background read must never overwrite a more recent optimistic change.
      if (
        active.current &&
        version === generation.current &&
        revision === mutation.current &&
        !pending.current
      ) {
        savedRef.current = result.saved;
        setSaved(result.saved);
      }
    } catch {
      // Keep the heart usable; the next focus will retry the background read.
    }
  }, [postId]);

  useFocusEffect(
    useCallback(() => {
      active.current = true;
      generation.current++;
      void reload();
      return () => {
        active.current = false;
        generation.current++;
      };
    }, [reload]),
  );

  const toggle = async () => {
    if (pending.current) return;
    const previous = savedRef.current;
    const next = !previous;
    pending.current = true;
    mutation.current++;
    savedRef.current = next;
    setSaved(next);
    setToast(null);
    let failed = false;
    try {
      await accountApi.setFavorite(postId, next);
    } catch (error) {
      failed = true;
      savedRef.current = previous;
      setSaved(previous);
      if (active.current)
        setToast({
          message:
            error instanceof Error ? error.message : t("common.requestFailed"),
        });
    } finally {
      pending.current = false;
      // Reconcile unknown initial state after failure, or a return during the write.
      if (active.current && failed) void reload();
    }
  };

  return (
    <View style={styles.root}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t(saved ? "account.unsave" : "account.savePost")}
        accessibilityState={{ selected: saved }}
        onPress={() => void toggle()}
        style={styles.button}
      >
        <Svg
          width={28}
          height={28}
          viewBox="0 0 24 24"
          fill={saved ? "#EF4444" : "none"}
          stroke="#EF4444"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <Path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z" />
        </Svg>
      </Pressable>
      {toast ? (
        <Animated.View
          pointerEvents="none"
          entering={FadeIn.duration(150)}
          exiting={FadeOut.duration(150)}
          style={styles.toast}
        >
          <Text
            accessibilityRole="alert"
            accessibilityLiveRegion="polite"
            style={styles.toastText}
          >
            {toast.message}
          </Text>
        </Animated.View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flexShrink: 0, width: 52, position: "relative" },
  button: {
    minHeight: 52,
    width: 52,
    alignItems: "center",
    justifyContent: "center",
  },
  toast: {
    position: "absolute",
    left: 0,
    bottom: 66,
    width: 260,
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 12,
    backgroundColor: "#24282B",
  },
  toastText: {
    color: "#FFFFFF",
    fontSize: 13,
    lineHeight: 20,
    fontFamily: Fonts.pretendardMedium,
  },
});
