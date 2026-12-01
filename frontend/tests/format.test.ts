import assert from "node:assert/strict";
import { describe, it } from "node:test";
import type { DokanEvent } from "../src/api/types.ts";
import { badgeOf, confidenceText, dayLabel, shortTime, time } from "../src/composables/format.ts";

function sample(overrides: Partial<DokanEvent> = {}): DokanEvent {
  return {
    id: "000000000000000000000001",
    ts: "2026-12-01T06:30:45.000Z",
    camera: "Cam 1",
    shelf: "Shelf B",
    type: "theft",
    status: "new",
    confidence: 0.87,
    level: "high",
    wrist: "right",
    where: "near hip (pocket)",
    note: "Water bottle",
    snapshot_url: "/api/snapshots/000000000000000000000001.jpg",
    reviewed_by: null,
    reviewed_at: null,
    ...overrides,
  };
}

describe("format helpers", () => {
  it("formats Asia/Dhaka time and shortTime", () => {
    assert.equal(time("2026-12-01T06:30:45.000Z"), "12:30:45");
    assert.equal(shortTime("2026-12-01T06:30:45.000Z"), "12:30");
  });

  it("labels today, yesterday, and older dates", () => {
    assert.equal(dayLabel(new Date().toISOString()), "Today");
    assert.equal(dayLabel(new Date(Date.now() - 86_400_000).toISOString()), "Yesterday");
    assert.match(dayLabel("2026-01-15T06:00:00.000Z"), /15 Jan/);
  });

  it("maps event review statuses to the right badge", () => {
    assert.deepEqual(badgeOf(sample({ type: "theft", status: "new" })), { key: "theft", label: "Theft" });
    assert.deepEqual(badgeOf(sample({ type: "normal", status: "ok" })), { key: "normal", label: "Normal" });
    assert.deepEqual(badgeOf(sample({ status: "checking" })), { key: "checking", label: "Checking" });
    assert.deepEqual(badgeOf(sample({ status: "confirmed" })), { key: "confirmed", label: "Confirmed" });
    assert.deepEqual(badgeOf(sample({ status: "false_alarm" })), { key: "false_alarm", label: "False alarm" });
  });

  it("formats confidence text with two decimal places", () => {
    assert.equal(confidenceText(sample({ level: "medium", confidence: 0.6 })), "medium (0.60)");
  });
});
