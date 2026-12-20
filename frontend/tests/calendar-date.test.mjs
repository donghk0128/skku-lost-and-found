import assert from "node:assert/strict";
import test from "node:test";
import { isAfterCalendarDay } from "../src/lib/calendar-date.ts";

test("today stays selectable through 23:59 while tomorrow and later days are disabled", () => {
  const today = new Date(2026, 11, 15, 9, 30);
  assert.equal(isAfterCalendarDay(new Date(2026, 11, 15, 23, 59), today), false);
  assert.equal(isAfterCalendarDay(new Date(2026, 11, 16, 0, 0), today), true);
  assert.equal(isAfterCalendarDay(new Date(2026, 11, 14, 23, 59), today), false);
  assert.equal(isAfterCalendarDay(new Date(2027, 0, 1), today), true);
});

test("the bound uses local days across month/year boundaries and midnight", () => {
  const today = new Date(2026, 11, 31, 23, 59);
  const tomorrow = new Date(2027, 0, 1, 0, 0);
  assert.equal(isAfterCalendarDay(tomorrow, today), true);
  assert.equal(isAfterCalendarDay(today, tomorrow), false);
  assert.equal(isAfterCalendarDay(tomorrow, tomorrow), false);
});
