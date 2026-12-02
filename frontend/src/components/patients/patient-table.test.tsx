import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PatientTable } from "@/components/patients/patient-table";
import { type Patient } from "@/types/patient";

const pushMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
  }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) =>
      ({
        "common.patient": "Patient",
        "common.dob": "DOB",
        "common.insurance": "Insurance",
        "common.status": "Status",
        "pages.patients.lastVisit": "Last visit",
        "pages.patients.viewRecord": "View record",
        "pages.reception.checkIn": "Check in",
        "pages.patients.scheduleAppointment": "Schedule appointment",
        "pages.patients.openChart": "Open chart",
        "pages.patients.reactivate": "Reactivate",
        "pages.patients.archive": "Archive",
        "pages.patients.noPatients": "No patients",
        "pages.patients.noPatientsDesc": "No patients found",
      })[key] ?? key,
  }),
}));

vi.mock("@/components/shared/row-actions", () => ({
  RowActions: ({ actions }: { actions: Array<{ id: string; label: string; onSelect?: () => void } | "separator"> }) => (
    <div>
      {actions.map((action, index) =>
        action === "separator" ? null : (
          <button key={`${action.id}-${index}`} type="button" onClick={action.onSelect}>
            {action.label}
          </button>
        ),
      )}
    </div>
  ),
}));

function patient(status: Patient["status"]): Patient {
  return {
    id: `patient-${status}`,
    mrn: `MRN-${status}`,
    firstName: status === "active" ? "Ada" : "Grace",
    lastName: status === "active" ? "Lovelace" : "Hopper",
    dateOfBirth: "1980-01-01",
    sex: "female",
    status,
    registeredAt: "2030-01-01T00:00:00Z",
  };
}

function renderTable(overrides: Partial<Parameters<typeof PatientTable>[0]> = {}) {
  return render(
    <PatientTable
      patients={[patient("active"), patient("inactive")]}
      page={1}
      pageSize={25}
      total={2}
      onPageChange={vi.fn()}
      {...overrides}
    />,
  );
}

describe("PatientTable lifecycle actions", () => {
  beforeEach(() => {
    pushMock.mockReset();
  });

  it("routes active rows to archive and inactive rows to reactivate", () => {
    const onArchive = vi.fn();
    const onReactivate = vi.fn();

    renderTable({ onArchive, onReactivate });

    fireEvent.click(screen.getByRole("button", { name: "Archive" }));
    fireEvent.click(screen.getByRole("button", { name: "Reactivate" }));

    expect(onArchive).toHaveBeenCalledWith(expect.objectContaining({ id: "patient-active" }));
    expect(onReactivate).toHaveBeenCalledWith(expect.objectContaining({ id: "patient-inactive" }));
  });
});
