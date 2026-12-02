import { describe, expect, it } from "vitest";

import { formatWaitMinutes, visitWaitMinutes } from "./visit-wait";

const NOW = Date.parse("2026-08-12T12:00:00+04:00");

describe("visit wait presentation", () => {
  it("calculates active waits using timezone-aware timestamps", () => {
    expect(
      visitWaitMinutes(
        { status: "checked_in", arrivedAt: "2026-08-12T10:30:00+04:00" },
        NOW,
      ),
    ).toBe(90);
  });

  it.each(["completed", "cancelled", "left_without_being_seen"] as const)(
    "does not expose a live wait for %s visits",
    (status) => {
      expect(
        visitWaitMinutes({ status, arrivedAt: "2026-08-01T08:00:00Z" }, NOW),
      ).toBeNull();
    },
  );

  it("returns no wait when the arrival timestamp is missing or invalid", () => {
    expect(visitWaitMinutes({ status: "triaged" }, NOW)).toBeNull();
    expect(visitWaitMinutes({ status: "triaged", arrivedAt: "not-a-date" }, NOW)).toBeNull();
  });

  it("never returns a negative wait for a future timestamp", () => {
    expect(
      visitWaitMinutes(
        { status: "triaged", arrivedAt: "2026-08-12T13:00:00+04:00" },
        NOW,
      ),
    ).toBe(0);
  });

  it("formats long waits as readable duration units instead of thousands of minutes", () => {
    expect(formatWaitMinutes(7077, { minute: "min", hour: "h", day: "d" })).toBe("4d 21h");
  });
});
