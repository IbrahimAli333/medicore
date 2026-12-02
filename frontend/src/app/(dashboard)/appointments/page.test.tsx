import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AppointmentsPage from "@/app/(dashboard)/appointments/page";
import { type SessionUser } from "@/lib/api/auth";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useAppointmentProviders, useAppointments, useUpdateAppointment } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import { useCreateVisit } from "@/lib/hooks/use-visits";
import { useAuthStore } from "@/store/auth-store";
import { type Appointment } from "@/types/appointment";
import { type Paginated } from "@/types/common";

const routerPushMock = vi.hoisted(() => vi.fn());
const useAppointmentsMock = vi.hoisted(() => vi.fn());
const useAppointmentProvidersMock = vi.hoisted(() => vi.fn());
const useUpdateAppointmentMock = vi.hoisted(() => vi.fn());
const useDepartmentsMock = vi.hoisted(() => vi.fn());
const useCreateVisitMock = vi.hoisted(() => vi.fn());
const createVisitMutateAsyncMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: routerPushMock,
  }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/appointments/appointment-table", () => ({
  AppointmentTable: ({
    appointments,
    onCheckIn,
  }: {
    appointments: Appointment[];
    onCheckIn?: (appointment: Appointment) => void;
  }) => {
    const appointment = appointments[0];
    return (
      <button
        type="button"
        disabled={!appointment}
        onClick={() => {
          if (appointment) onCheckIn?.(appointment);
        }}
      >
        Check in appointment
      </button>
    );
  },
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointments: useAppointmentsMock,
  useAppointmentProviders: useAppointmentProvidersMock,
  useUpdateAppointment: useUpdateAppointmentMock,
}));

vi.mock("@/lib/hooks/use-departments", () => ({
  useDepartments: useDepartmentsMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useCreateVisit: useCreateVisitMock,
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

function paginated<T>(data: T[]): Paginated<T> {
  return {
    data,
    page: 1,
    pageSize: 25,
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

const appointment: Appointment = {
  id: "appointment-1",
  patientId: "patient-1",
  patientName: "Mina Aliyeva",
  patientMrn: "MRN-1",
  doctorId: "doctor-1",
  doctorName: "Dr. Leyla Karimova",
  departmentId: "dept-1",
  departmentName: "Cardiology",
  type: "consultation",
  startAt: "2026-06-07T10:00:00.000Z",
  durationMinutes: 30,
  status: "confirmed",
  reason: "Follow-up",
};

describe("AppointmentsPage check-in safety", () => {
  beforeEach(() => {
    routerPushMock.mockReset();
    useAppointmentsMock.mockReset();
    useAppointmentProvidersMock.mockReset();
    useUpdateAppointmentMock.mockReset();
    useDepartmentsMock.mockReset();
    useCreateVisitMock.mockReset();
    createVisitMutateAsyncMock.mockReset();
    useAuthStore.getState().clear();

    useAppointmentsMock.mockReturnValue(queryResult(paginated([appointment])));
    useAppointmentProvidersMock.mockReturnValue(queryResult(paginated([])));
    useUpdateAppointmentMock.mockReturnValue({ mutate: vi.fn() });
    useDepartmentsMock.mockReturnValue(
      queryResult(
        paginated([
          {
            id: "dept-1",
            code: "CARD",
            name: "Cardiology",
            status: "active",
            createdAt: "2026-06-07T00:00:00.000Z",
          },
        ]),
      ),
    );
    useCreateVisitMock.mockReturnValue({ mutateAsync: createVisitMutateAsyncMock });
  });

  it("routes appointment-list check-in through reception instead of creating a visit", () => {
    setUserRole(ROLES.RECEPTIONIST);

    render(<AppointmentsPage />);

    fireEvent.click(screen.getByRole("button", { name: "Check in appointment" }));

    expect(routerPushMock).toHaveBeenCalledWith("/reception/check-in?appointmentId=appointment-1");
    expect(useCreateVisit).not.toHaveBeenCalled();
    expect(createVisitMutateAsyncMock).not.toHaveBeenCalled();
    expect(useAppointments).toHaveBeenCalled();
    expect(useAppointmentProviders).toHaveBeenCalled();
    expect(useUpdateAppointment).toHaveBeenCalled();
    expect(useDepartments).toHaveBeenCalled();
  });
});
