import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import CheckInPage from "@/app/(dashboard)/reception/check-in/page";
import { useAppointment } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import { usePatient, usePatients } from "@/lib/hooks/use-patients";
import { useVisits } from "@/lib/hooks/use-visits";
import { type Paginated } from "@/types/common";
import { type Patient } from "@/types/patient";

const routerPushMock = vi.hoisted(() => vi.fn());
const searchParamsMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: routerPushMock,
  }),
  useSearchParams: searchParamsMock,
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/patients/patient-banner", () => ({
  PatientBanner: () => <div>Patient banner</div>,
}));

vi.mock("@/components/patients/patient-lifecycle-stepper", () => ({
  nextActionFromStage: () => null,
  PatientLifecycleStepper: () => <div>Lifecycle</div>,
}));

vi.mock("@/components/visits/check-in-flow", () => ({
  CheckInFlow: () => <div>Check-in flow rendered</div>,
  CheckInPatientMissing: ({ message }: { message: string }) => <div>{message}</div>,
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointment: vi.fn(),
}));

vi.mock("@/lib/hooks/use-departments", () => ({
  useDepartments: vi.fn(),
}));

vi.mock("@/lib/hooks/use-patients", () => ({
  usePatient: vi.fn(),
  usePatients: vi.fn(),
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useVisits: vi.fn(),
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

function errorResult(error: Error, refetch = vi.fn()) {
  return {
    data: undefined,
    error,
    isError: true,
    isLoading: false,
    refetch,
  };
}

function paginated<T>(data: T[]): Paginated<T> {
  return {
    data,
    page: 1,
    pageSize: 25,
    total: data.length,
  };
}

const patient: Patient = {
  id: "patient-1",
  mrn: "MRN-1",
  firstName: "Mina",
  lastName: "Aliyeva",
  dateOfBirth: "1990-04-15",
  sex: "female",
  status: "active",
  registeredAt: "2026-06-07T00:00:00.000Z",
};

describe("CheckInPage department lookup", () => {
  beforeEach(() => {
    routerPushMock.mockReset();
    searchParamsMock.mockReturnValue(new URLSearchParams("patientId=patient-1"));
    vi.mocked(useAppointment).mockReset();
    vi.mocked(useDepartments).mockReset();
    vi.mocked(usePatient).mockReset();
    vi.mocked(usePatients).mockReset();
    vi.mocked(useVisits).mockReset();

    vi.mocked(useAppointment).mockReturnValue(queryResult(null) as unknown as ReturnType<typeof useAppointment>);
    vi.mocked(usePatient).mockReturnValue(queryResult(patient) as unknown as ReturnType<typeof usePatient>);
    vi.mocked(usePatients).mockReturnValue(queryResult(paginated([])) as unknown as ReturnType<typeof usePatients>);
    vi.mocked(useVisits).mockReturnValue(queryResult(paginated([])) as unknown as ReturnType<typeof useVisits>);
    vi.mocked(useDepartments).mockReturnValue(queryResult(paginated([])) as unknown as ReturnType<typeof useDepartments>);
  });

  it("renders a retryable department lookup error before walk-in check-in", () => {
    const refetch = vi.fn();
    vi.mocked(useDepartments).mockReturnValue(
      errorResult(new Error("Department lookup failed"), refetch) as unknown as ReturnType<typeof useDepartments>,
    );

    render(<CheckInPage />);

    expect(screen.getByRole("alert")).toHaveTextContent("pages.reception.departmentsUnavailable");
    expect(screen.getByText("Department lookup failed")).toBeInTheDocument();
    expect(screen.queryByText("Check-in flow rendered")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "common.tryAgain" }));
    expect(refetch).toHaveBeenCalled();
  });
});
