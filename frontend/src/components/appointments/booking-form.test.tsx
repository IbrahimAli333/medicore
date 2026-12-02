import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BookingForm } from "@/components/appointments/booking-form";
import { type AppointmentProvider, type TimeSlot } from "@/types/appointment";
import { type Department } from "@/types/department";
import { type Patient } from "@/types/patient";

const routerBackMock = vi.hoisted(() => vi.fn());
const routerPushMock = vi.hoisted(() => vi.fn());
const useAvailableAppointmentSlotsMock = vi.hoisted(() => vi.fn());
const useCreateAppointmentMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    back: routerBackMock,
    push: routerPushMock,
  }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
    formatDate: (value: string) => value,
  }),
}));

vi.mock("@/components/appointments/appointment-type-badge", () => ({
  AppointmentTypeBadge: ({ type }: { type: string }) => <span>{type}</span>,
}));

vi.mock("@/components/appointments/department-select", () => ({
  DepartmentSelect: ({
    id,
    value,
    onChange,
    departments,
  }: {
    id?: string;
    value?: string;
    onChange: (value: string) => void;
    departments: Department[];
  }) => (
    <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">Select department</option>
      {departments.map((department) => (
        <option key={department.id} value={department.id}>
          {department.name}
        </option>
      ))}
    </select>
  ),
}));

vi.mock("@/components/appointments/doctor-select", () => ({
  DoctorSelect: ({
    id,
    value,
    onChange,
    doctors,
  }: {
    id?: string;
    value?: string;
    onChange: (value: string) => void;
    doctors: AppointmentProvider[];
  }) => (
    <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">Select clinician</option>
      {doctors.map((doctor) => (
        <option key={doctor.id} value={doctor.id}>
          {doctor.fullName}
        </option>
      ))}
    </select>
  ),
}));

vi.mock("@/components/patients/patient-banner", () => ({
  PatientBanner: () => <div>Patient banner</div>,
}));

vi.mock("@/components/patients/patient-search-combobox", () => ({
  PatientSearchCombobox: ({ id, value }: { id?: string; value?: string }) => (
    <input id={id} readOnly value={value ?? ""} />
  ),
}));

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAvailableAppointmentSlots: useAvailableAppointmentSlotsMock,
  useCreateAppointment: useCreateAppointmentMock,
}));

function slotsResult({
  slots,
  error,
}: {
  slots?: TimeSlot[];
  error?: Error;
}) {
  return {
    data: slots,
    error: error ?? null,
    isError: Boolean(error),
    isLoading: false,
    isSuccess: !error,
    refetch: vi.fn(),
  };
}

const departments: Department[] = [
  {
    id: "dept-1",
    code: "CARD",
    name: "Cardiology",
    status: "active",
    createdAt: "2026-06-07T00:00:00.000Z",
  },
];

const doctors: AppointmentProvider[] = [
  {
    id: "doctor-1",
    fullName: "Dr. Leyla Karimova",
    firstName: "Leyla",
    lastName: "Karimova",
    role: "doctor",
    departmentId: "dept-1",
    departmentName: "Cardiology",
    status: "active",
  },
];

const patients: Patient[] = [
  {
    id: "patient-1",
    mrn: "MRN-1",
    firstName: "Mina",
    lastName: "Aliyeva",
    dateOfBirth: "1990-04-15",
    sex: "female",
    status: "active",
    registeredAt: "2026-06-07T00:00:00.000Z",
  },
];

function renderForm() {
  render(
    <BookingForm
      departments={departments}
      doctors={doctors}
      patients={patients}
      defaultPatientId="patient-1"
    />,
  );
  fireEvent.change(screen.getByLabelText(/common\.department/), {
    target: { value: "dept-1" },
  });
  fireEvent.change(screen.getByLabelText(/pages\.appointments\.clinician/), {
    target: { value: "doctor-1" },
  });
}

describe("BookingForm availability states", () => {
  beforeEach(() => {
    routerBackMock.mockReset();
    routerPushMock.mockReset();
    useAvailableAppointmentSlotsMock.mockReset();
    useCreateAppointmentMock.mockReset();
    useCreateAppointmentMock.mockReturnValue({ mutateAsync: vi.fn(), isPending: false });
  });

  it("shows a retryable availability error instead of no slots when the slot API fails", () => {
    useAvailableAppointmentSlotsMock.mockReturnValue(
      slotsResult({ error: new Error("Slot lookup failed") }),
    );

    renderForm();

    expect(screen.getByRole("alert")).toHaveTextContent("pages.appointments.slotErrorTitle");
    expect(screen.getByText("Slot lookup failed")).toBeInTheDocument();
    expect(screen.queryByText("pages.appointments.noSlots")).not.toBeInTheDocument();
  });

  it("preserves the true no-slot empty state", () => {
    useAvailableAppointmentSlotsMock.mockReturnValue(slotsResult({ slots: [] }));

    renderForm();

    expect(screen.getByText("pages.appointments.noSlots")).toBeInTheDocument();
    expect(screen.queryByText("pages.appointments.slotErrorTitle")).not.toBeInTheDocument();
  });
});
