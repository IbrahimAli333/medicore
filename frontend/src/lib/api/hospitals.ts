import { type Hospital } from "@/types/hospital";

import { apiGet } from "./client";
import { type components } from "./generated";

type HospitalDto = components["schemas"]["UserHospitalRead"];

function toHospital(dto: HospitalDto): Hospital {
  return {
    id: dto.id,
    name: dto.name,
    shortName: dto.short_name,
    timezone: dto.timezone,
    country: dto.country,
    isActive: dto.is_active,
    role: dto.role,
    isDefault: dto.is_default,
    membershipIsActive: dto.membership_is_active,
    staffCareSetting: dto.staff_care_setting ?? undefined,
    assignedModules: dto.assigned_modules ?? [],
  };
}

export const hospitalsApi = {
  /** Hospitals the current user has access to. */
  listMine: () => apiGet<HospitalDto[]>("/me/hospitals").then((items) => items.map(toHospital)),
};
