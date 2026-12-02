import { AxiosError } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { appointmentsApi } from "./appointments";

const defaultAdapter = apiClient.defaults.adapter;

describe("appointmentsApi.availableSlots", () => {
  afterEach(() => {
    apiClient.defaults.adapter = defaultAdapter;
    vi.restoreAllMocks();
  });

  it("loads appointment slots from the backend availability endpoint", async () => {
    const response = {
      data: [
        {
          start: "2030-01-02T09:00:00+04:00",
          duration_minutes: 30,
          available: false,
          unavailable_reason: "booked",
        },
      ],
      status: 200,
      statusText: "OK",
      headers: {},
      config: {},
    } as unknown as Awaited<ReturnType<typeof apiClient.get>>;
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValue(response);

    const slots = await appointmentsApi.availableSlots({
      doctorId: "doctor-1",
      departmentId: "department-1",
      date: "2030-01-02",
      durationMinutes: 30,
    });

    expect(getSpy).toHaveBeenCalledWith("/appointments/slots", {
      params: {
        doctor_id: "doctor-1",
        department_id: "department-1",
        date: "2030-01-02",
        duration_minutes: 30,
        timezone_offset_minutes: new Date("2030-01-02T00:00:00").getTimezoneOffset(),
      },
    });
    expect(slots).toEqual([
      {
        start: "2030-01-02T09:00:00+04:00",
        durationMinutes: 30,
        available: false,
        unavailableReason: "booked",
      },
    ]);
  });

  it("preserves provider overlap conflict status and message", async () => {
    apiClient.defaults.adapter = async (config) => {
      throw new AxiosError(
        "Conflict",
        AxiosError.ERR_BAD_REQUEST,
        config,
        undefined,
        {
          data: { detail: "Doctor already has an overlapping appointment" },
          status: 409,
          statusText: "Conflict",
          headers: {},
          config,
        },
      );
    };

    await expect(
      appointmentsApi.create({
        patientId: "patient-1",
        doctorId: "doctor-1",
        departmentId: "department-1",
        startAt: "2030-01-02T09:30:00Z",
        durationMinutes: 30,
        status: "scheduled",
        type: "consultation",
      }),
    ).rejects.toMatchObject({
      status: 409,
      message: "Doctor already has an overlapping appointment",
    });
  });
});
