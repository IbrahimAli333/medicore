import { describe, expect, it } from "vitest";

import { notificationEntityHref, withoutRawEntityId } from "./notification-utils";

const VISIT_ID = "9d560d8d-4e77-4d1a-88d1-bfddc04e2f5a";

describe("notification entity presentation", () => {
  it("removes a raw visit UUID from visible text while retaining it for navigation", () => {
    const visible = withoutRawEntityId(
      `Encounter ${VISIT_ID} is ready for clinical workflow.`,
      "visit",
    );

    expect(visible).toBe("Encounter is ready for clinical workflow.");
    expect(visible).not.toContain(VISIT_ID);
    expect(notificationEntityHref("visit", VISIT_ID)).toBe(`/visits/${VISIT_ID}`);
  });

  it("does not rewrite identifiers for unrelated entity types", () => {
    expect(withoutRawEntityId(`Claim ${VISIT_ID}`, "claim")).toBe(`Claim ${VISIT_ID}`);
  });
});
