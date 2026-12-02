import { pathAllowedByOperatingProfile, type StaffAccessProfile } from "@/config/operating-profile";
import {
  BACKEND_ASSIGNABLE_ROLES,
  BACKEND_ROLE_PERMISSIONS,
  BACKEND_ROLES,
  type BackendPermission,
  type BackendRole,
} from "@/lib/auth/backend-permissions.generated";
import { ALL_ROLES, ROLES, type Role } from "@/lib/constants/roles";

export const CAPABILITY_PERMISSIONS = {
  PATIENTS_VIEW: "patients.view",
  PATIENTS_MANAGE: "patients.manage",
  APPOINTMENTS_VIEW: "appointments.view",
  APPOINTMENTS_MANAGE: "appointments.manage",
  VISITS_VIEW: "visits.view",
  VISITS_MANAGE: "visits.manage",
  INPATIENT_VIEW: "inpatient.view",
  INPATIENT_MANAGE: "inpatient.manage",
  ED_VIEW: "emergency.view",
  ED_MANAGE: "emergency.manage",
  SURGERY_VIEW: "surgery.view",
  SURGERY_MANAGE: "surgery.manage",
  AI_VIEW: "ai.view",
  AI_USE: "ai.use",
  AI_MANAGE: "ai.manage",
  CLINICAL_VIEW: "clinical.view",
  CLINICAL_MANAGE: "clinical.manage",
  CLINICAL_SIGN: "clinical.sign",
  DEPARTMENTS_VIEW: "departments.view",
  DEPARTMENTS_MANAGE: "departments.manage",
  STAFF_VIEW: "staff.view",
  STAFF_MANAGE: "staff.manage",
  BILLING_VIEW: "billing.view",
  BILLING_MANAGE: "billing.manage",
  INSURANCE_VIEW: "insurance.view",
  INSURANCE_MANAGE: "insurance.manage",
  CLAIM_SUBMIT: "insurance.claim_submit",
  FINANCE_VIEW: "finance.view",
  FINANCE_MANAGE: "finance.manage",
  LABORATORY_VIEW: "laboratory.view",
  LABORATORY_MANAGE: "laboratory.manage",
  RADIOLOGY_VIEW: "radiology.view",
  RADIOLOGY_MANAGE: "radiology.manage",
  PHARMACY_VIEW: "pharmacy.view",
  PHARMACY_MANAGE: "pharmacy.manage",
  INVENTORY_VIEW: "inventory.view",
  INVENTORY_MANAGE: "inventory.manage",
  NOTIFICATIONS_VIEW: "notifications.view",
  NOTIFICATIONS_MANAGE: "notifications.manage",
  ANALYTICS_VIEW: "analytics.view",
  ANALYTICS_MANAGE: "analytics.manage",
  AUDIT_LOGS_VIEW: "audit_logs.view",
  AUDIT_LOGS_MANAGE: "audit_logs.manage",
  ADMIN_SETTINGS_VIEW: "admin_settings.view",
  ADMIN_SETTINGS_MANAGE: "admin_settings.manage",
} as const satisfies Record<string, BackendPermission>;

export const CAPABILITY_ALIASES = {
  PATIENT_REGISTER: "PATIENTS_MANAGE",
  PATIENT_EDIT: "PATIENTS_MANAGE",
  PATIENT_DELETE: "PATIENTS_MANAGE",
  APPOINTMENT_VIEW: "APPOINTMENTS_VIEW",
  APPOINTMENT_BOOK: "APPOINTMENTS_MANAGE",
  APPOINTMENT_CANCEL: "APPOINTMENTS_MANAGE",
  VISIT_VIEW: "VISITS_VIEW",
  VISIT_TRIAGE: "VISITS_MANAGE",
  DEPARTMENT_VIEW: "DEPARTMENTS_VIEW",
  DEPARTMENT_MANAGE: "DEPARTMENTS_MANAGE",
  STAFF_ASSIGN_DEPARTMENT: "STAFF_MANAGE",
  AUDIT_VIEW: "AUDIT_LOGS_VIEW",
  USER_MANAGE: "STAFF_MANAGE",
  SETTINGS_MANAGE: "ADMIN_SETTINGS_MANAGE",
} as const satisfies Record<string, keyof typeof CAPABILITY_PERMISSIONS>;

const UX_CAPABILITY_ROLES = {
  VISIT_TAKE: [ROLES.ADMIN, ROLES.DOCTOR],
  VISIT_DISCHARGE: [ROLES.ADMIN, ROLES.DOCTOR],
} as const satisfies Record<string, readonly Role[]>;

type BackendCapability = keyof typeof CAPABILITY_PERMISSIONS;
type AliasCapability = keyof typeof CAPABILITY_ALIASES;
type UxCapability = keyof typeof UX_CAPABILITY_ROLES;

export type Capability = BackendCapability | AliasCapability | UxCapability;

function isBackendRole(role: Role): role is BackendRole {
  return (BACKEND_ROLES as readonly string[]).includes(role);
}

export function hasBackendPermission(
  role: Role | null | undefined,
  permission: BackendPermission,
): boolean {
  if (!role || !isBackendRole(role)) return false;
  return (BACKEND_ROLE_PERMISSIONS[role] as readonly BackendPermission[]).includes(permission);
}

/**
 * Roles the caller may assign, in display order. Generated from the backend's
 * role-assignment matrix, so the UI never offers a role the API would refuse.
 */
export function assignableRoles(callerRole: Role | null | undefined): readonly Role[] {
  if (!callerRole || !isBackendRole(callerRole)) return [];
  return BACKEND_ASSIGNABLE_ROLES[callerRole];
}

/** Whether the caller may manage (edit, re-role) an account that holds ``targetRole``. */
export function canManageAccountRole(callerRole: Role | null | undefined, targetRole: Role): boolean {
  return assignableRoles(callerRole).includes(targetRole);
}

function rolesForPermission(permission: BackendPermission): readonly Role[] {
  return ALL_ROLES.filter((role) => hasBackendPermission(role, permission));
}

const backendCapabilities = Object.fromEntries(
  Object.entries(CAPABILITY_PERMISSIONS).map(([capability, permission]) => [
    capability,
    rolesForPermission(permission),
  ]),
) as Record<BackendCapability, readonly Role[]>;

const aliasCapabilities = Object.fromEntries(
  Object.entries(CAPABILITY_ALIASES).map(([capability, target]) => [
    capability,
    backendCapabilities[target],
  ]),
) as Record<AliasCapability, readonly Role[]>;

export const CAPABILITIES = {
  ...backendCapabilities,
  ...aliasCapabilities,
  ...UX_CAPABILITY_ROLES,
} satisfies Record<Capability, readonly Role[]>;

export function hasCapability(
  role: Role | null | undefined,
  capability: Capability,
): boolean {
  if (!role) return false;
  return (CAPABILITIES[capability] as readonly Role[]).includes(role);
}

const ROUTE_CAPABILITIES: Array<[RegExp, Capability]> = [
  [/^\/patients\/new(?:\/|$)/, "PATIENT_REGISTER"],
  [/^\/patients(?:\/|$)/, "PATIENTS_VIEW"],
  [/^\/appointments\/new(?:\/|$)/, "APPOINTMENT_BOOK"],
  [/^\/appointments(?:\/|$)/, "APPOINTMENTS_VIEW"],
  [/^\/reception(?:\/|$)/, "APPOINTMENTS_VIEW"],
  [/^\/visits(?:\/|$)/, "VISITS_VIEW"],
  [/^\/inpatient(?:\/|$)/, "INPATIENT_VIEW"],
  [/^\/ed(?:\/|$)/, "ED_VIEW"],
  [/^\/surgery(?:\/|$)/, "SURGERY_VIEW"],
  [/^\/ai-assistant(?:\/|$)/, "AI_VIEW"],
  [/^\/clinical(?:\/|$)/, "CLINICAL_VIEW"],
  [/^\/notifications(?:\/|$)/, "NOTIFICATIONS_VIEW"],
  [/^\/departments(?:\/|$)/, "DEPARTMENTS_VIEW"],
  [/^\/staff(?:\/|$)/, "STAFF_VIEW"],
  [/^\/users(?:\/|$)/, "USER_MANAGE"],
  [/^\/laboratory(?:\/|$)/, "LABORATORY_VIEW"],
  [/^\/imaging(?:\/|$)/, "RADIOLOGY_VIEW"],
  [/^\/pharmacy(?:\/|$)/, "PHARMACY_VIEW"],
  [/^\/inventory(?:\/|$)/, "INVENTORY_VIEW"],
  [/^\/insurance(?:\/|$)/, "INSURANCE_VIEW"],
  [/^\/billing(?:\/|$)/, "BILLING_VIEW"],
  [/^\/analytics(?:\/|$)/, "ANALYTICS_VIEW"],
  [/^\/audit-logs(?:\/|$)/, "AUDIT_LOGS_VIEW"],
  [/^\/admin(?:\/|$)/, "ADMIN_SETTINGS_VIEW"],
];

export function requiredCapabilityForPath(pathname: string): Capability | null {
  return ROUTE_CAPABILITIES.find(([pattern]) => pattern.test(pathname))?.[1] ?? null;
}

export function canAccessPath(
  role: Role | null | undefined,
  pathname: string,
  access?: StaffAccessProfile | null,
): boolean {
  const capability = requiredCapabilityForPath(pathname);
  const capabilityAllowed = capability ? hasCapability(role, capability) : true;
  return capabilityAllowed && pathAllowedByOperatingProfile(role, pathname, access);
}
