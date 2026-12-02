import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { Stepper } from "@/components/shared/stepper";
import { I18nProvider } from "@/i18n";

const steps = [
  { id: "demographics", label: "Demographics", description: "Identity" },
  { id: "contact", label: "Contact", description: "Address" },
  { id: "emergency", label: "Emergency", description: "Next of kin" },
  { id: "insurance", label: "Insurance", description: "Coverage" },
  { id: "clinical", label: "Clinical", description: "Allergies" },
  { id: "review", label: "Review", description: "Confirm" },
];

describe("Stepper", () => {
  beforeEach(() => {
    window.localStorage.clear();
    // The assertions below use the English label; pin it as the saved UI language.
    window.localStorage.setItem("hms_locale", "en");
  });

  it("uses a wrapped mobile layout for horizontal multi-step flows", async () => {
    const { container } = render(
      <I18nProvider>
        <Stepper steps={steps} current={0} />
      </I18nProvider>,
    );

    expect(await screen.findByLabelText("Progress")).toHaveClass(
      "grid",
      "grid-cols-2",
      "sm:flex",
    );
    expect(container.querySelector('[aria-hidden="true"]')).toHaveClass(
      "hidden",
      "sm:block",
    );
  });
});
