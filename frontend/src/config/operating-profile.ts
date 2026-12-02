import { routes } from "@/config/routes";
import { ROLES, type Role } from "@/lib/constants/roles";

export const OPERATING_PROFILES = {
  CLINIC: "clinic",
  HOSPITAL: "hospital",
} as const;

export type OperatingProfile =
  (typeof OPERATING_PROFILES)[keyof typeof OPERATING_PROFILES];

export type HospitalOnlyModuleId = "inpatient" | "emergency" | "surgery";

export interface StaffAccessProfile {
  assignedModules: readonly string[];
  staffCareSetting?: string;
}

const configuredProfile =
  process.env.NEXT_PUBLIC_OPERATING_PROFILE ??
  process.env.NEXT_PUBLIC_MEDICORE_OPERATING_PROFILE ??
  OPERATING_PROFILES.CLINIC;

export const activeOperatingProfile: OperatingProfile =
  configuredProfile === OPERATING_PROFILES.HOSPITAL
    ? OPERATING_PROFILES.HOSPITAL
    : OPERATING_PROFILES.CLINIC;

export const isClinicOperatingProfile =
  activeOperatingProfile === OPERATING_PROFILES.CLINIC;

const hospitalOnlyModules = new Set<string>([
  "inpatient",
  "emergency",
  "surgery",
]);

const hospitalOnlyCareSettings = new Set<string>([
  "stasionar",
  "emergency",
  "operating_room",
  "icu",
  "ward",
]);

const clinicLandingByRole: Partial<Record<Role, string>> = {
  [ROLES.ADMIN]: routes.admin.overview,
  [ROLES.RECEPTIONIST]: routes.reception,
  [ROLES.DOCTOR]: routes.visits.list,
  [ROLES.NURSE]: routes.visits.list,
  [ROLES.LAB_TECHNICIAN]: routes.laboratory.list,
  [ROLES.RADIOLOGY_TECHNICIAN]: routes.imaging.list,
  [ROLES.RADIOLOGIST]: routes.imaging.list,
  [ROLES.PHARMACIST]: routes.pharmacy.list,
  [ROLES.FINANCE_STAFF]: routes.billing.list,
  [ROLES.BILLING_OFFICER]: routes.billing.list,
  [ROLES.INSURANCE_OFFICER]: routes.insurance.list,
  [ROLES.INVENTORY_MANAGER]: routes.inventory.list,
  [ROLES.HR_STAFF]: routes.staff.list,
  [ROLES.DEPARTMENT_MANAGER]: routes.dashboard,
};

const hospitalOnlyRoutePatterns = [
  { pattern: /^\/inpatient(?:\/|$)/, moduleId: "inpatient" },
  { pattern: /^\/ed(?:\/|$)/, moduleId: "emergency" },
  { pattern: /^\/surgery(?:\/|$)/, moduleId: "surgery" },
] as const;

const specialtyCareSettings: Partial<Record<HospitalOnlyModuleId, string>> = {
  emergency: "emergency",
  surgery: "operating_room",
};

function isAdmin(role: Role | null | undefined): boolean {
  return role === ROLES.ADMIN;
}

export function moduleAllowedByOperatingProfile(
  role: Role | null | undefined,
  moduleId: string,
  access?: StaffAccessProfile | null,
): boolean {
  if (isAdmin(role) || !hospitalOnlyModules.has(moduleId)) return true;
  if (access) {
    const assigned = access.assignedModules.length === 0 || access.assignedModules.includes(moduleId);
    const requiredCareSetting = specialtyCareSettings[moduleId as HospitalOnlyModuleId];
    return assigned && (!requiredCareSetting || access.staffCareSetting === requiredCareSetting);
  }
  return !isClinicOperatingProfile;
}

export function pathAllowedByOperatingProfile(
  role: Role | null | undefined,
  pathname: string,
  access?: StaffAccessProfile | null,
): boolean {
  if (isAdmin(role)) return true;
  const match = hospitalOnlyRoutePatterns.find(({ pattern }) => pattern.test(pathname));
  if (!match) return true;
  return moduleAllowedByOperatingProfile(role, match.moduleId, access);
}

export function careSettingAllowedByOperatingProfile(
  role: Role | null | undefined,
  careSetting: string | undefined | null,
): boolean {
  if (!isClinicOperatingProfile || isAdmin(role) || !careSetting) return true;
  return !hospitalOnlyCareSettings.has(careSetting);
}

export function defaultLandingForOperatingProfile(
  role: Role | null | undefined,
  fallback: string,
): string {
  if (!isClinicOperatingProfile || !role) return fallback;
  return clinicLandingByRole[role] ?? fallback;
}
