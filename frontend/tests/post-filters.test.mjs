import assert from "node:assert/strict";
import test from "node:test";
import { emptyPostFilters, hasPostFilters, normalizePostFilters, postFiltersQuery, postFilterTimeError } from "../src/lib/post-filters.ts";

test("search remains one phrase and OR elements remain repeated parameters", () => {
  const value = { ...emptyPostFilters(), q: " 검정 에어팟 ", category_id: 1,
    title_terms: ["혹시", "저기"], location_terms: ["디도 뒷문", "학생회관"],
    event_start_at: "2026-11-24T10:00:00.000Z", event_end_at: "2026-11-24T12:00:00.000Z" };
  const query = postFiltersQuery(value);
  assert.deepEqual(query.getAll("q"), ["검정 에어팟"]);
  assert.deepEqual(query.getAll("title_terms"), ["혹시", "저기"]);
  assert.deepEqual(query.getAll("location_terms"), ["디도 뒷문", "학생회관"]);
  assert.equal(query.get("event_start_at"), value.event_start_at);
  assert.equal(query.get("event_end_at"), value.event_end_at);
  assert.equal(query.has("event_at"), false);
  assert.equal(query.get("category_id"), "1");
});

test("time ranges require both ends, allow a point and compare absolute times", () => {
  const range = { ...emptyPostFilters(), event_start_at: "2026-12-10T10:00:00+09:00", event_end_at: null };
  assert.equal(hasPostFilters(range), true);
  assert.equal(postFilterTimeError(range), "incomplete");
  range.event_end_at = "2026-12-10T01:00:00Z";
  assert.equal(postFilterTimeError(range), null);
  range.event_end_at = "2026-12-10T00:59:59Z";
  assert.equal(postFilterTimeError(range), "reversed");
  assert.equal(postFilterTimeError(emptyPostFilters()), null);
});

test("clearing search preserves the other types, and empty filters send no constraints", () => {
  const value = { ...emptyPostFilters(), title_terms: ["혹시"], q: " " };
  assert.equal(postFiltersQuery(value).has("q"), false);
  assert.deepEqual(postFiltersQuery(value).getAll("title_terms"), ["혹시"]);
  assert.equal(hasPostFilters(value), true);
  assert.equal(hasPostFilters(emptyPostFilters()), false);
  assert.equal(postFiltersQuery(emptyPostFilters()).toString(), "");
});

test("normalization drops empty entries and case duplicates without splitting spaces or mutating a snapshot", () => {
  const value = { ...emptyPostFilters(), title_terms: [" AirPods Pro ", "airpods pro", "AirPods  Pro", " "] };
  const normalized = normalizePostFilters(value);
  assert.deepEqual(normalized.title_terms, ["AirPods Pro", "AirPods  Pro"]);
  assert.equal(value.title_terms.length, 4);
  normalized.title_terms.push("new");
  assert.equal(value.title_terms.length, 4);
});
