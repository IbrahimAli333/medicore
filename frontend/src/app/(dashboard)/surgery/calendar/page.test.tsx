import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import SurgeryCalendarPage from "@/app/(dashboard)/surgery/calendar/page";
import { surgeryInitialTab } from "@/lib/utils/surgery-route";

vi.mock("@/app/(dashboard)/surgery/page", () => ({
  default: () => <div data-testid="surgery-workspace">calendar workspace</div>,
}));

describe("SurgeryCalendarPage", () => {
  it("renders the authorized surgery workspace with the calendar tab selected", () => {
    render(<SurgeryCalendarPage />);

    expect(screen.getByTestId("surgery-workspace")).toHaveTextContent("calendar workspace");
    expect(surgeryInitialTab("/surgery/calendar")).toBe("calendar");
    expect(surgeryInitialTab("/surgery")).toBe("board");
  });
});
