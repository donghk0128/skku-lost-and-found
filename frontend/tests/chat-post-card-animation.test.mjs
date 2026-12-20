import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import test from "node:test";
import ts from "typescript";

function load(source, dependencies) {
  const code = ts.transpileModule(readFileSync(source, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true },
  }).outputText;
  const module = { exports: {} };
  vm.runInNewContext(code, { module, exports: module.exports, __DEV__: false,
    require: name => {
      assert.ok(name in dependencies, `Unexpected dependency: ${name}`);
      return dependencies[name];
    },
  });
  return module.exports;
}

test("chat entry and card collapse send valid rotation values to the native renderer", () => {
  const easing = { cubic: value => value, quad: value => value, inOut: fn => fn };
  // Run the installed withTiming factory as on the UI runtime: its result is
  // an animation object, unlike the numeric result of the initial JS style pass.
  const { withTiming } = load(new URL("../node_modules/react-native-reanimated/src/animation/timing.ts", import.meta.url), {
    "../Easing": { Easing: easing },
    "./util": { defineAnimation: (_initial, factory) => factory(),
      getReduceMotionForAnimation: () => false },
  });
  const updaters = [];
  const values = [];
  const jsx = (type, props) => ({ type, props });
  const { default: Card } = load(new URL("../src/components/ChatPostCard.tsx", import.meta.url), {
    "react/jsx-runtime": { jsx, jsxs: jsx },
    react: { useCallback: fn => fn, useState: initial => [initial, () => {}] },
    "expo-router": { useFocusEffect: () => {}, useRouter: () => ({}) },
    "react-native": { ActivityIndicator: "ActivityIndicator", Image: "Image", Pressable: "Pressable",
      StyleSheet: { create: value => value }, Text: "Text", View: "View" },
    "react-native-svg": { __esModule: true, default: "Svg", Path: "Path" },
    "react-native-reanimated": { __esModule: true, default: { View: "Animated.View" },
      Easing: easing, withTiming,
      useAnimatedStyle: updater => { updaters.push(updater); return {}; },
      useSharedValue: initial => {
        const shared = { value: initial, get() { return this.value; }, set(value) { this.value = value; } };
        values.push(shared);
        return shared;
      },
    },
    "@/constants/theme": { Colors: {}, Fonts: {} },
    "@/i18n/LocaleProvider": { useLocale: () => ({ t: key => key, locale: "ko" }) },
    "@/lib/auth-api": { ApiError: class extends Error {} },
    "@/lib/post-location": { postLocationText: () => null },
    "@/lib/posts-api": {},
  });
  const available = Card({ postId: "post", title: "Wallet" });
  available.type(available.props);
  const rotation = () => {
    const style = updaters.map(updater => updater()).find(value => value.transform);
    const animation = style.transform[0].rotate;
    return typeof animation === "object" ? animation.current : animation;
  };
  assert.equal(rotation(), "0deg");
  values[2].value = 0;
  assert.equal(rotation(), "180deg");
  // The Android native serializer removes `deg` and calls std::stod.
  assert.ok(Number.isFinite(Number(rotation().slice(0, -3))));
});
