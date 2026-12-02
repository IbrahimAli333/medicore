import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ClinicalNoteDialog, ClinicalOrderDialog } from "@/components/clinical/clinical-workflow-dialogs";
import { I18nProvider } from "@/i18n";
import { type Patient } from "@/types/patient";

const patients: Patient[] = [
  {
    id: "patient-1",
    mrn: "MRN-1",
    firstName: "Ada",
    lastName: "Lovelace",
    dateOfBirth: "1980-01-01",
    sex: "female",
    status: "active",
    registeredAt: "2026-01-01T00:00:00Z",
  },
];

function renderOrderDialog(onConfirm = vi.fn()) {
  render(
    <I18nProvider>
      <ClinicalOrderDialog
        open
        onOpenChange={() => undefined}
        patients={patients}
        defaultPatientId="patient-1"
        defaultVisitId="visit-1"
        onConfirm={onConfirm}
      />
    </I18nProvider>,
  );
  return onConfirm;
}

function renderNoteDialog(onConfirm = vi.fn(), defaultVisitId?: string) {
  render(
    <I18nProvider>
      <ClinicalNoteDialog
        open
        onOpenChange={() => undefined}
        patients={patients}
        defaultPatientId="patient-1"
        defaultVisitId={defaultVisitId}
        onConfirm={onConfirm}
      />
    </I18nProvider>,
  );
  return onConfirm;
}

function choose(selectName: string, optionName: string) {
  fireEvent.click(screen.getByRole("combobox", { name: new RegExp(selectName) }));
  fireEvent.click(screen.getByRole("option", { name: optionName }));
}

function fieldTextbox(label: string) {
  const field = screen.getByText(label).closest("div");
  if (!field) throw new Error(`Field not found: ${label}`);
  return within(field).getByRole("textbox");
}

describe("ClinicalOrderDialog imaging bridge", () => {
  beforeEach(() => {
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        // These assertions are in English; pin it as the saved UI language.
        getItem: vi.fn((key: string) => (key === "hms_locale" ? "en" : null)),
        setItem: vi.fn(),
        removeItem: vi.fn(),
        clear: vi.fn(),
      },
    });
  });

  it("reveals imaging fields when imaging order type is selected", () => {
    renderOrderDialog();

    expect(screen.queryByLabelText(/Body part/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Study description/)).not.toBeInTheDocument();

    choose("Order type", "Imaging");

    expect(screen.getByLabelText(/Modality/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Body part/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Study description/)).toBeInTheDocument();
  });

  it("submits typed imaging bridge data for imaging orders", () => {
    const onConfirm = renderOrderDialog();

    choose("Order type", "Imaging");
    choose("Modality", "CT");
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: "CT head" } });
    fireEvent.change(screen.getByLabelText(/Body part/), { target: { value: "Head" } });
    fireEvent.change(screen.getByLabelText(/Study description/), {
      target: { value: "CT head without contrast" },
    });
    fireEvent.change(screen.getByLabelText(/Clinical indication/), {
      target: { value: "Acute head trauma" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Place order" }));

    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({
        patientId: "patient-1",
        visitId: "visit-1",
        orderType: "imaging",
        priority: "routine",
        title: "CT head",
        clinicalIndication: "Acute head trauma",
        imagingOrder: {
          modality: "CT",
          priority: "routine",
          bodyPart: "Head",
          studyDescription: "CT head without contrast",
          clinicalIndication: "Acute head trauma",
        },
      }),
    );
  });

  it("does not include imaging bridge data for non-imaging orders", () => {
    const onConfirm = renderOrderDialog();

    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: "CBC" } });
    fireEvent.click(screen.getByRole("button", { name: "Place order" }));

    expect(screen.queryByLabelText(/Body part/)).not.toBeInTheDocument();
    const payload = vi.mocked(onConfirm).mock.calls[0]![0];
    expect(payload.orderType).toBe("laboratory");
    expect(payload.imagingOrder).toBeUndefined();
  });
});

describe("ClinicalNoteDialog visit context", () => {
  beforeEach(() => {
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        // These assertions are in English; pin it as the saved UI language.
        getItem: vi.fn((key: string) => (key === "hms_locale" ? "en" : null)),
        setItem: vi.fn(),
        removeItem: vi.fn(),
        clear: vi.fn(),
      },
    });
  });

  it("includes the default visit ID when creating a note from a visit chart", () => {
    const onConfirm = renderNoteDialog(vi.fn(), "visit-1");

    fireEvent.change(fieldTextbox("Title"), { target: { value: "Progress note" } });
    fireEvent.change(fieldTextbox("Assessment"), { target: { value: "Improving" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(onConfirm).toHaveBeenCalledWith(
      expect.objectContaining({
        patientId: "patient-1",
        visitId: "visit-1",
        title: "Progress note",
        assessment: "Improving",
      }),
    );
  });

  it("keeps patient-only notes unlinked when no visit context is provided", () => {
    const onConfirm = renderNoteDialog();

    fireEvent.change(fieldTextbox("Title"), { target: { value: "Patient note" } });
    fireEvent.change(fieldTextbox("Assessment"), { target: { value: "Stable" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    const payload = vi.mocked(onConfirm).mock.calls[0]![0];
    expect(payload.patientId).toBe("patient-1");
    expect(payload.visitId).toBeUndefined();
  });
});
