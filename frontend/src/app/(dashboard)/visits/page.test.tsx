import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import VisitsPage from "@/app/(dashboard)/visits/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useAssignVisitProvider,
  useTakeVisit,
  useUpdateVisit,
  useVisits,
} from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";
import { type Visit } from "@/types/visit";

const pushMock = vi.hoisted(() => vi.fn());
const useVisitsMock = vi.hoisted(() => vi.fn());
const useDepartmentsMock = vi.hoisted(() => vi.fn());
const useAppointmentProvidersMock = vi.hoisted(() => vi.fn());
const useUpdateVisitMock = vi.hoisted(() => vi.fn());
const useAssignVisitProviderMock = vi.hoisted(() => vi.fn());
const useTakeVisitMock = vi.hoisted(() => vi.fn());
const updateVisitMutateAsyncMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
  }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string, params?: Record<string, string>) =>
      params?.patient ? `${key} ${params.patient}` : key,
  }),
}));

vi.mock("@/components/shared/confirm-dialog", () => ({
  ConfirmDialog: ({
    open,
    title,
    confirmLabel,
    onConfirm,
  }: {
    open: boolean;
    title: string;
    confirmLabel?: string;
    onConfirm: () => void | Promise<void>;
  }) =>
    open ? (
      <div>
        <p>{title}</p>
        <button type="button" onClick={() => onConfirm()}>
          {confirmLabel ?? "Confirm"}
        </button>
      </div>
    ) : null,
}));

vi.mock("@/components/ui/tabs", () => ({
  Tabs: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  TabsContent: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  TabsList: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  TabsTrigger: ({ children }: { children: ReactNode }) => (
    <button type="button">{children}</button>
  ),
}));

vi.mock("@/components/visits/provider-assignment-dialog", () => ({
  ProviderAssignmentDialog: () => null,
}));

vi.mock("@/components/visits/waiting-queue", () => ({
  WaitingQueue: ({
    visits,
    onAssign,
    onTake,
  }: {
    visits: Visit[];
    onAssign?: (visit: Visit) => void;
    onTake?: (visit: Visit) => void;
  }) => (
    <div data-testid="waiting-visits">
      {visits.map((visit) => visit.id).join(",")}
      {onAssign && visits[0] ? (
        <button type="button" onClick={() => onAssign(visits[0]!)}>
          assign-provider
        </button>
      ) : null}
      {onTake && visits[0] ? (
        <button type="button" onClick={() => onTake(visits[0]!)}>
          take-visit
        </button>
      ) : null}
    </div>
  ),
}));

vi.mock("@/components/visits/active-encounters", () => ({
  ActiveEncounters: ({
    visits,
    onMarkReady,
    onComplete,
  }: {
    visits: Visit[];
    onMarkReady?: (visit: Visit) => void;
    onComplete?: (visit: Visit) => void;
  }) => (
    <div data-testid={onComplete ? "discharge-visits" : "active-visits"}>
      {visits.map((visit) => visit.id).join(",")}
      {onMarkReady && visits[0] ? (
        <button type="button" onClick={() => onMarkReady(visits[0]!)}>
          mark-ready
        </button>
      ) : null}
      {onComplete && visits[0] ? (
        <button type="button" onClick={() => onComplete(visits[0]!)}>
          complete-board
        </button>
      ) : null}
    </div>
  ),
}));

vi.mock("@/lib/hooks/use-keyboard-shortcut", () => ({
  useKeyboardShortcut: vi.fn(),
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointmentProviders: useAppointmentProvidersMock,
}));

vi.mock("@/lib/hooks/use-departments", () => ({
  useDepartments: useDepartmentsMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useVisits: useVisitsMock,
  useUpdateVisit: useUpdateVisitMock,
  useAssignVisitProvider: useAssignVisitProviderMock,
  useTakeVisit: useTakeVisitMock,
}));

vi.mock("@/lib/utils/toast", () => ({
  toastError: vi.fn(),
  toastSaved: vi.fn(),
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

function paginated<T>(data: T[]) {
  return {
    data,
    page: 1,
    pageSize: 100,
    total: data.length,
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

function visit(
  id: string,
  status: Visit["status"],
  type: Visit["type"] = "outpatient",
): Visit {
  return {
    id,
    encounterNumber: `ENC-${id}`,
    patientId: `patient-${id}`,
    patientName: `Patient ${id}`,
    patientMrn: `MRN-${id}`,
    patientSex: "female",
    patientDob: "1990-04-15",
    departmentId: "dept-1",
    departmentName: "Cardiology",
    doctorName: "Dr. Leyla Karimova",
    type,
    serviceType: "consultation",
    status,
    acuity: 3,
    arrivedAt: "2026-06-07T10:00:00.000Z",
    chiefComplaint: "Follow-up",
  } as Visit;
}

describe("VisitsPage role gates", () => {
  beforeEach(() => {
    pushMock.mockReset();
    updateVisitMutateAsyncMock.mockReset();
    useAuthStore.getState().clear();
    vi.mocked(useVisits).mockReset();
    vi.mocked(useDepartments).mockReset();
    vi.mocked(useAppointmentProviders).mockReset();
    vi.mocked(useUpdateVisit).mockReset();
    vi.mocked(useAssignVisitProvider).mockReset();
    vi.mocked(useTakeVisit).mockReset();

    updateVisitMutateAsyncMock.mockResolvedValue({});
    useVisitsMock.mockReturnValue(
      queryResult(
        paginated([
          visit("waiting", "checked_in"),
          visit("active", "with_provider"),
          visit("ready", "ready_for_discharge"),
        ]),
      ),
    );
    useDepartmentsMock.mockReturnValue(queryResult(paginated([])));
    useAppointmentProvidersMock.mockReturnValue(queryResult(paginated([])));
    useUpdateVisitMock.mockReturnValue({
      isPending: false,
      mutateAsync: updateVisitMutateAsyncMock,
    });
    useAssignVisitProviderMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
    useTakeVisitMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
  });

  it("does not expose doctor-only board actions to reception users with broad visit manage", () => {
    setUserRole(ROLES.RECEPTIONIST);

    render(<VisitsPage />);

    expect(screen.getByText("assign-provider")).toBeInTheDocument();
    expect(screen.queryByText("take-visit")).not.toBeInTheDocument();
    expect(screen.queryByText("mark-ready")).not.toBeInTheDocument();
    expect(screen.queryByText("complete-board")).not.toBeInTheDocument();
  });

  it("requests only live workflow statuses and groups mixed waiting and in-progress visits", () => {
    useVisitsMock.mockReturnValue(
      queryResult(
        paginated([
          visit("checked-in", "checked_in", "emergency"),
          visit("triaged", "triaged"),
          visit("with-provider", "with_provider"),
          visit("ready", "ready_for_discharge"),
          visit("terminal", "completed"),
        ]),
      ),
    );
    setUserRole(ROLES.RECEPTIONIST);

    render(<VisitsPage />);

    expect(useVisits).toHaveBeenCalledWith(
      expect.objectContaining({
        page: 1,
        pageSize: 100,
        status: ["checked_in", "triaged", "with_provider", "ready_for_discharge"],
      }),
    );
    expect(screen.getByTestId("waiting-visits")).toHaveTextContent("checked-in,triaged");
    expect(screen.getAllByTestId("active-visits")[0]).toHaveTextContent("with-provider");
    expect(screen.getAllByTestId("active-visits")[1]).toHaveTextContent("ready");
    expect(screen.queryByText("terminal")).not.toBeInTheDocument();
  });

  it("requires confirmation before completing a visit from the board", async () => {
    setUserRole(ROLES.DOCTOR);

    render(<VisitsPage />);

    expect(screen.getByText("take-visit")).toBeInTheDocument();
    expect(screen.getByText("mark-ready")).toBeInTheDocument();
    fireEvent.click(screen.getByText("complete-board"));

    expect(updateVisitMutateAsyncMock).not.toHaveBeenCalled();
    expect(
      screen.getByText("pages.visits.completeVisitTitle Patient ready"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "pages.visits.completeVisit" }));

    await waitFor(() => {
      expect(updateVisitMutateAsyncMock).toHaveBeenCalledWith({
        id: "ready",
        payload: {
          status: "completed",
          dischargedAt: expect.any(String),
        },
      });
    });
  });
});
