import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CheckInFlow } from "@/components/visits/check-in-flow";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useCreateVisit } from "@/lib/hooks/use-visits";
import { type AppointmentProvider } from "@/types/appointment";
import { type Paginated } from "@/types/common";
import { type Department } from "@/types/department";
import { type Patient } from "@/types/patient";

const routerPushMock = vi.hoisted(() => vi.fn());
const useAppointmentProvidersMock = vi.hoisted(() => vi.fn());
const useCreateVisitMock = vi.hoisted(() => vi.fn());
const createVisitMutateAsyncMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    back: vi.fn(),
    push: routerPushMock,
  }),
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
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
    <select
      id={id}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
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

vi.mock("@/lib/hooks/use-appointments", () => ({
  useAppointmentProviders: useAppointmentProvidersMock,
}));

vi.mock("@/lib/hooks/use-visits", () => ({
  useCreateVisit: useCreateVisitMock,
}));

vi.mock("@/lib/hooks/use-keyboard-shortcut", () => ({
  useKeyboardShortcut: vi.fn(),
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

function paginated<T>(data: T[]): Paginated<T> {
  return {
    data,
    page: 1,
    pageSize: 100,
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
  phone: "+994501234567",
  status: "active",
  registeredAt: "2026-06-07T00:00:00.000Z",
};

const department: Department = {
  id: "dept-1",
  code: "CARD",
  name: "Cardiology",
  status: "active",
  createdAt: "2026-06-07T00:00:00.000Z",
};

const clinician: AppointmentProvider = {
  id: "doctor-1",
  fullName: "Dr. Leyla Karimova",
  firstName: "Leyla",
  lastName: "Karimova",
  role: "doctor",
  departmentId: "dept-1",
  departmentName: "Cardiology",
  status: "active",
};

async function advanceToIntake() {
  fireEvent.change(screen.getByLabelText(/checkIn\.dobPerPatient/), {
    target: { value: patient.dateOfBirth },
  });
  fireEvent.click(screen.getByLabelText("checkIn.identityCheckbox"));
  fireEvent.click(screen.getByRole("button", { name: "patientRegistration.continue" }));
  await screen.findByText("checkIn.insuranceTitle");

  fireEvent.click(screen.getByRole("button", { name: "patientRegistration.continue" }));
  await screen.findByText("checkIn.intakeTitle");

  await screen.findByLabelText(/checkIn\.receivingDepartment/);
}

async function completeWalkInIntake({ doctorId }: { doctorId?: string } = {}) {
  fireEvent.change(screen.getByLabelText(/checkIn\.receivingDepartment/), {
    target: { value: "dept-1" },
  });
  if (doctorId) {
    fireEvent.change(screen.getByLabelText("checkIn.clinician"), {
      target: { value: doctorId },
    });
  }
  fireEvent.change(screen.getByLabelText(/pages\.visits\.chiefComplaint/), {
    target: { value: "Chest discomfort" },
  });
  fireEvent.click(screen.getByRole("button", { name: "patientRegistration.continue" }));

  await screen.findByText("checkIn.whereNext");
}

describe("CheckInFlow walk-in doctor safety", () => {
  beforeEach(() => {
    routerPushMock.mockReset();
    useAppointmentProvidersMock.mockReset();
    useCreateVisitMock.mockReset();
    createVisitMutateAsyncMock.mockReset();

    createVisitMutateAsyncMock.mockResolvedValue({ id: "visit-1" });
    useCreateVisitMock.mockReturnValue({ mutateAsync: createVisitMutateAsyncMock });
    useAppointmentProvidersMock.mockReturnValue(queryResult(paginated([])));
  });

  it("blocks walk-in submit when no clinician or department-head fallback is available", async () => {
    render(<CheckInFlow patient={patient} departments={[department]} />);

    await advanceToIntake();
    await completeWalkInIntake();
    fireEvent.click(screen.getByRole("button", { name: "checkIn.complete" }));

    expect(await screen.findByText("validation.clinicianRequired")).toBeInTheDocument();
    expect(createVisitMutateAsyncMock).not.toHaveBeenCalled();
    expect(useCreateVisit).toHaveBeenCalled();
    expect(useAppointmentProviders).toHaveBeenCalled();
  });

  it("includes the selected doctor ID when walk-in check-in is valid", async () => {
    useAppointmentProvidersMock.mockReturnValue(queryResult(paginated([clinician])));

    render(<CheckInFlow patient={patient} departments={[department]} />);

    await advanceToIntake();
    await completeWalkInIntake({ doctorId: "doctor-1" });
    fireEvent.click(screen.getByRole("button", { name: "checkIn.complete" }));

    await waitFor(() => {
      expect(createVisitMutateAsyncMock).toHaveBeenCalledWith(
        expect.objectContaining({
          patientId: "patient-1",
          departmentId: "dept-1",
          doctorId: "doctor-1",
          reason: "Chest discomfort",
        }),
      );
    });
    expect(routerPushMock).toHaveBeenCalledWith("/visits/visit-1");
  });

  it("uses a matching department-head doctor as the walk-in fallback", async () => {
    useAppointmentProvidersMock.mockReturnValue(queryResult(paginated([clinician])));

    render(
      <CheckInFlow
        patient={patient}
        departments={[
          {
            ...department,
            headStaffName: "Leyla Karimova",
          },
        ]}
      />,
    );

    await advanceToIntake();
    await completeWalkInIntake();
    fireEvent.click(screen.getByRole("button", { name: "checkIn.complete" }));

    await waitFor(() => {
      expect(createVisitMutateAsyncMock).toHaveBeenCalledWith(
        expect.objectContaining({
          doctorId: "doctor-1",
        }),
      );
    });
  });
});
