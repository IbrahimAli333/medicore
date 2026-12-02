import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { NotificationEntityText } from "./notification-entity-text";

const VISIT_ID = "9d560d8d-4e77-4d1a-88d1-bfddc04e2f5a";

describe("NotificationEntityText", () => {
  it("hides the raw UUID while its visit link keeps the underlying identifier", () => {
    render(
      <NotificationEntityText
        text={`Encounter ${VISIT_ID} checked in.`}
        sourceEntityType="visit"
        sourceEntityId={VISIT_ID}
      />,
    );

    expect(screen.queryByText(VISIT_ID, { exact: false })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Encounter checked in." })).toHaveAttribute(
      "href",
      `/visits/${VISIT_ID}`,
    );
  });
});
