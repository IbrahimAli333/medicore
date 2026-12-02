import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import VisitDetailPage from "@/app/(dashboard)/visits/[id]/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useClinicalNotes } from "@/lib/hooks/use-clinical";
import {
  useAssignVisitProvider,
  useTakeVisit,
  useUpdateVisit,
  useVisit,
} from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";
import { type Visit } from "@/types/visit";

const useVisitMock = vi.hoisted(() => vi.fn());
const useClinicalNotesMock = vi.hoisted(() => vi.fn());
const useAppointmentProvidersMock = vi.hoisted(() => vi.fn());
const useUpdateVisitMock = vi.hoisted(() => vi.fn());
const useAssignVisitProviderMock = vi.hoisted(() => vi.fn());
const useTakeVisitMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "visit-1" }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string, params?: Record<string, string>) =>
      params?.patient ? `${key} ${params.patient}` : key,
  }),
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointmentProviders: useAppointmentProvidersMock,
}));

vi.mock("@/lib/hooks/use-clinical", () => ({
  useClinicalNotes: useClinicalNotesMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useVisit: useVisitMock,
  useUpdateVisit: useUpdateVisitMock,
  useAssignVisitProvider: useAssignVisitProviderMock,
  useTakeVisit: useTakeVisitMock,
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

function setUserRole(role: Role) {
  const user: SessionUser = {
    id: `user-${role}`,
    name: role,
    email: `${role}@example.test`,
    role,
    globalRole: role,
    mfaEnabled: false,
  };
  useAuthStore.getState().setUser(user);
}

const visit = {
  id: "visit-1",
  encounterNumber: "ENC-1",
  patientId: "patient-1",
  patientName: "Mina Aliyeva",
  patientMrn: "MRN-1",
  patientSex: "female",
  patientDob: "1990-04-15",
  departmentId: "dept-1",
  departmentName: "Cardiology",
  doctorName: "Dr. Leyla Karimova",
  type: "outpatient",
  serviceType: "consultation",
  status: "checked_in",
  acuity: 3,
  arrivedAt: "2026-06-07T10:00:00.000Z",
  chiefComplaint: "Follow-up",
} as Visit;

describe("VisitDetailPage clinical gate", () => {
  beforeEach(() => {
    useAuthStore.getState().clear();
    vi.mocked(useVisit).mockReset();
    vi.mocked(useClinicalNotes).mockReset();
    vi.mocked(useUpdateVisit).mockReset();
    vi.mocked(useAssignVisitProvider).mockReset();
    vi.mocked(useTakeVisit).mockReset();
    useAppointmentProvidersMock.mockReset();

    useVisitMock.mockReturnValue(queryResult(visit));
    useClinicalNotesMock.mockReturnValue(queryResult([]));
    useAppointmentProvidersMock.mockReturnValue(queryResult({ data: [] }));
    useUpdateVisitMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    useAssignVisitProviderMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    useTakeVisitMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
  });

  it("disables notes lookup and hides the Notes tab for non-clinical visit users", () => {
    setUserRole(ROLES.RECEPTIONIST);

    render(<VisitDetailPage />);

    expect(useClinicalNotes).toHaveBeenCalledWith(
      { visitId: undefined, pageSize: 100 },
      { enabled: false },
    );
    expect(screen.queryByText("pages.visits.notes")).not.toBeInTheDocument();
  });
});
