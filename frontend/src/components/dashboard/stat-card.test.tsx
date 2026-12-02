import { render } from "@testing-library/react";
import { Activity } from "lucide-react";
import { describe, expect, it } from "vitest";

import { StatCard } from "./stat-card";

describe("StatCard responsive containment", () => {
  it("allows long metric labels to shrink inside a two-column mobile grid", () => {
    const { container } = render(
      <StatCard label="Average waiting and room occupancy" value="18m" icon={Activity} />,
    );

    expect(container.firstElementChild).toHaveClass("min-w-0");
    expect(container.firstElementChild?.firstElementChild).toHaveClass("min-w-0");
  });
});
