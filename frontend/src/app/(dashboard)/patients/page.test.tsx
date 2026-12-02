import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import PatientsPage from "@/app/(dashboard)/patients/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES } from "@/lib/constants/roles";
import { useArchivePatient, usePatients, useReactivatePatient } from "@/lib/hooks/use-patients";
import { useAuthStore } from "@/store/auth-store";
import { type Patient } from "@/types/patient";

const pushMock = vi.hoisted(() => vi.fn());
const usePatientsMock = vi.hoisted(() => vi.fn());
const useArchivePatientMock = vi.hoisted(() => vi.fn());
const useReactivatePatientMock = vi.hoisted(() => vi.fn());
const archiveMutateAsyncMock = vi.hoisted(() => vi.fn());
const reactivateMutateAsyncMock = vi.hoisted(() => vi.fn());
const toastSuccessMock = vi.hoisted(() => vi.fn());
const toastErrorMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
  }),
}));

vi.mock("sonner", () => ({
  toast: {
    success: toastSuccessMock,
    error: toastErrorMock,
  },
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/layout/breadcrumbs", () => ({
  Breadcrumbs: () => null,
}));

vi.mock("@/components/shared/page-header", () => ({
  PageHeader: ({ title, actions }: { title: string; actions?: ReactNode }) => (
    <header>
      <h1>{title}</h1>
      {actions}
    </header>
  ),
}));

vi.mock("@/components/shared/filter-bar", () => ({
  FilterBar: ({ onChange }: { onChange: (id: string, value: string) => void }) => (
    <button type="button" onClick={() => onChange("status", "inactive")}>
      filter-inactive
    </button>
  ),
}));

vi.mock("@/components/patients/patient-table", () => ({
  PatientTable: ({
    patients,
    onArchive,
    onReactivate,
  }: {
    patients: Patient[];
    onArchive?: (patient: Patient) => void;
    onReactivate?: (patient: Patient) => void;
  }) => (
    <div>
      {patients.map((patient) =>
        patient.status === "inactive" ? (
          <button
            key={patient.id}
            type="button"
            onClick={() => onReactivate?.(patient)}
          >
            reactivate-{patient.id}
          </button>
        ) : (
          <button
            key={patient.id}
            type="button"
            onClick={() => onArchive?.(patient)}
          >
            archive-{patient.id}
          </button>
        ),
      )}
    </div>
  ),
}));

vi.mock("@/lib/hooks/use-keyboard-shortcut", () => ({
  useKeyboardShortcut: vi.fn(),
}));

vi.mock("@/lib/hooks/use-patients", () => ({
  usePatients: usePatientsMock,
  useArchivePatient: useArchivePatientMock,
  useReactivatePatient: useReactivatePatientMock,
}));

function queryResult<T>(data: T) {
  return {
    data,
    error: null,
    isError: false,
    isLoading: false,
    refetch: vi.fn(),
  };
}

function paginated(data: Patient[]) {
  return {
    data,
    page: 1,
    pageSize: 25,
    total: data.length,
  };
}

function patient(status: Patient["status"]): Patient {
  return {
    id: status === "active" ? "patient-active" : "patient-inactive",
    mrn: `MRN-${status}`,
    firstName: status === "active" ? "Ada" : "Grace",
    lastName: status === "active" ? "Lovelace" : "Hopper",
    dateOfBirth: "1980-01-01",
    sex: "female",
    status,
    registeredAt: "2030-01-01T00:00:00Z",
  };
}

function setAdminUser() {
  const user: SessionUser = {
    id: "admin-1",
    name: "Admin",
    email: "admin@example.test",
    role: ROLES.ADMIN,
    globalRole: ROLES.ADMIN,
    mfaEnabled: false,
  };
  useAuthStore.getState().setUser(user);
}

describe("PatientsPage lifecycle actions", () => {
  beforeEach(() => {
    pushMock.mockReset();
    archiveMutateAsyncMock.mockReset();
    reactivateMutateAsyncMock.mockReset();
    toastSuccessMock.mockReset();
    toastErrorMock.mockReset();
    useAuthStore.getState().clear();
    vi.mocked(usePatients).mockReset();
    vi.mocked(useArchivePatient).mockReset();
    vi.mocked(useReactivatePatient).mockReset();
    setAdminUser();

    usePatientsMock.mockReturnValue(queryResult(paginated([patient("active")])));
    useArchivePatientMock.mockReturnValue({
      isPending: false,
      mutateAsync: archiveMutateAsyncMock,
    });
    useReactivatePatientMock.mockReturnValue({
      isPending: false,
      mutateAsync: reactivateMutateAsyncMock,
    });
  });

  it("archives active patients through the archive mutation", async () => {
    archiveMutateAsyncMock.mockResolvedValue({
      ...patient("active"),
      status: "inactive",
    });

    render(<PatientsPage />);

    fireEvent.click(screen.getByRole("button", { name: "archive-patient-active" }));

    await waitFor(() => {
      expect(archiveMutateAsyncMock).toHaveBeenCalledWith("patient-active");
    });
    expect(toastSuccessMock).toHaveBeenCalledWith("pages.patients.archivedToast", {
      description: "Ada Lovelace",
    });
  });

  it("reactivates inactive patients and surfaces API failures", async () => {
    usePatientsMock.mockReturnValue(queryResult(paginated([patient("inactive")])));
    reactivateMutateAsyncMock.mockRejectedValue(new Error("Only inactive patients can be reactivated"));

    render(<PatientsPage />);

    fireEvent.click(screen.getByRole("button", { name: "reactivate-patient-inactive" }));

    await waitFor(() => {
      expect(reactivateMutateAsyncMock).toHaveBeenCalledWith("patient-inactive");
    });
    expect(toastErrorMock).toHaveBeenCalledWith("pages.patients.reactivateFailed", {
      description: "Only inactive patients can be reactivated",
    });
  });

  it("requests archived rows when patient managers filter by inactive status", async () => {
    render(<PatientsPage />);

    fireEvent.click(screen.getByRole("button", { name: "filter-inactive" }));

    await waitFor(() => {
      expect(usePatientsMock).toHaveBeenLastCalledWith(
        expect.objectContaining({
          status: "inactive",
          includeArchived: true,
        }),
      );
    });
  });
});
