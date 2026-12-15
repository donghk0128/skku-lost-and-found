import assert from "node:assert/strict";
import test from "node:test";
import { postLocationText } from "../src/lib/post-location.ts";

test("only building names change with locale, preserving details and location order", () => {
  const post = { location_text: "삼성학술정보관 4층 소파 옆", locations: [
    { location_id: "nsc_samsung_library", location_text: "4층 소파 옆", display_text: "삼성학술정보관 4층 소파 옆",
      display_text_en: "Samsung Library 4층 소파 옆" },
    { location_id: null, location_text: "버스 정류장", display_text: "버스 정류장", display_text_en: "버스 정류장" },
  ] };
  assert.equal(postLocationText(post, "en"), "Samsung Library 4층 소파 옆\n버스 정류장");
  assert.equal(postLocationText(post, "ko"), "삼성학술정보관 4층 소파 옆\n버스 정류장");
  assert.equal(postLocationText(post, "en", ", "), "Samsung Library 4층 소파 옆, 버스 정류장");
  assert.equal(post.locations[0].location_text, "4층 소파 옆");
});

test("older server responses and posts without canonical names keep their saved text", () => {
  assert.equal(postLocationText({ location_text: "구형 장소" }, "en"), "구형 장소");
  assert.equal(postLocationText({ location_text: "학생회관", locations: [
    { location_text: "앞문", display_text: "학생회관 앞문" },
  ] }, "en"), "학생회관 앞문");
  assert.equal(postLocationText({ location_text: null, locations: [] }, "en"), null);
});
