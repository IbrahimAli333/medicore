import {
  Activity,
  Ambulance,
  BarChart3,
  Bed,
  Boxes,
  BrainCircuit,
  Building2,
  CalendarDays,
  ClipboardPenLine,
  ClipboardList,
  FlaskConical,
  type LucideIcon,
  Pill,
  Receipt,
  ScanLine,
  Scissors,
  ShieldCheck,
  Stethoscope,
  Users,
  Wallet,
} from "lucide-react";

import { routes } from "@/config/routes";
import { type TranslationKey } from "@/i18n/dictionaries";
import {
  defaultLandingForOperatingProfile,
  moduleAllowedByOperatingProfile,
} from "@/config/operating-profile";
import { CAPABILITIES, type Capability, hasCapability } from "@/lib/auth/permissions";
import { ROLES, type Role } from "@/lib/constants/roles";

/**
 * Module ↔ role visibility map. Each entry is a navigable surface the user can
 * legitimately spend time in. The Admin Workforce Management screens render
 * this as an "Access preview" so reviewers can see at a glance what the role
 * will and won't be able to do — without needing to remember the capability
 * matrix from §2 of the handoff.
 *
 * Source of truth for the capability gate stays `CAPABILITIES`; this registry
 * is a presentational projection of that map.
 */
export interface ModuleAccess {
  id: ModuleId;
  label: string;
  description: string;
  href: string;
  icon: LucideIcon;
  viewCapability: Capability;
  manageCapability?: Capability;
}

export type ModuleId =
  | "reception"
  | "patients"
  | "appointments"
  | "visits"
  | "inpatient"
  | "emergency"
  | "surgery"
  | "aiAssistant"
  | "clinical"
  | "departments"
  | "staff"
  | "users"
  | "imaging"
  | "laboratory"
  | "pharmacy"
  | "inventory"
  | "insurance"
  | "billing"
  | "analytics"
  | "audit"
  | "admin";

/** Dictionary keys for module names; the English `label` stays as the source. */
export const MODULE_LABEL_KEYS: Record<ModuleId, TranslationKey> = {
  reception: "nav.reception",
  patients: "nav.patients",
  appointments: "nav.appointments",
  visits: "nav.visits",
  inpatient: "nav.inpatient",
  emergency: "nav.emergency",
  surgery: "nav.surgery",
  aiAssistant: "nav.draftHelper",
  clinical: "nav.clinicalNotes",
  departments: "nav.departments",
  staff: "nav.staff",
  users: "nav.users",
  imaging: "nav.imaging",
  laboratory: "nav.laboratory",
  pharmacy: "nav.pharmacy",
  inventory: "nav.stock",
  insurance: "nav.insurance",
  billing: "nav.billing",
  analytics: "nav.reports",
  audit: "nav.auditLogs",
  admin: "nav.administration",
};

export const MODULES: ModuleAccess[] = [
  {
    id: "reception",
    label: "Reception",
    description: "Walk-in registration, check-in queue, patient intake.",
    href: routes.reception,
    icon: ClipboardList,
    viewCapability: "APPOINTMENTS_VIEW",
    manageCapability: "APPOINTMENTS_MANAGE",
  },
  {
    id: "patients",
    label: "Patients",
    description: "Charts, allergies, lifecycle, demographics.",
    href: routes.patients.list,
    icon: Stethoscope,
    viewCapability: "PATIENTS_VIEW",
    manageCapability: "PATIENTS_MANAGE",
  },
  {
    id: "appointments",
    label: "Appointments",
    description: "Bookings, slot board, cancellations.",
    href: routes.appointments.list,
    icon: CalendarDays,
    viewCapability: "APPOINTMENTS_VIEW",
    manageCapability: "APPOINTMENTS_MANAGE",
  },
  {
    id: "visits",
    label: "Visits",
    description: "Encounters, triage, discharge, notes.",
    href: routes.visits.list,
    icon: Activity,
    viewCapability: "VISITS_VIEW",
    manageCapability: "VISITS_MANAGE",
  },
  {
    id: "inpatient",
    label: "Inpatients",
    description: "Admitted patients, ward boards, beds, nursing tasks.",
    href: routes.inpatient.list,
    icon: Bed,
    viewCapability: "INPATIENT_VIEW",
    manageCapability: "INPATIENT_MANAGE",
  },
  {
    id: "emergency",
    label: "Emergency",
    description: "ED arrivals, triage, rooms, critical queues, and dispositions.",
    href: routes.ed.list,
    icon: Ambulance,
    viewCapability: "ED_VIEW",
    manageCapability: "ED_MANAGE",
  },
  {
    id: "surgery",
    label: "Surgery",
    description: "OR scheduling, teams, pre-op, intra-op, PACU, and supplies.",
    href: routes.surgery.list,
    icon: Scissors,
    viewCapability: "SURGERY_VIEW",
    manageCapability: "SURGERY_MANAGE",
  },
  {
    id: "aiAssistant",
    label: "Draft helper",
    description: "Reviewed note drafts and operational summaries.",
    href: routes.aiAssistant,
    icon: BrainCircuit,
    viewCapability: "AI_VIEW",
    manageCapability: "AI_MANAGE",
  },
  {
    id: "clinical",
    label: "Clinical notes",
    description: "Notes, orders, care plans, and discharge summaries.",
    href: routes.clinical.list,
    icon: ClipboardPenLine,
    viewCapability: "CLINICAL_VIEW",
    manageCapability: "CLINICAL_MANAGE",
  },
  {
    id: "departments",
    label: "Departments",
    description: "Org structure, beds, ownership.",
    href: routes.departments.list,
    icon: Building2,
    viewCapability: "DEPARTMENTS_VIEW",
    manageCapability: "DEPARTMENTS_MANAGE",
  },
  {
    id: "staff",
    label: "Staff",
    description: "Workforce directory, shift status, assignments.",
    href: routes.staff.list,
    icon: Users,
    viewCapability: "STAFF_VIEW",
    manageCapability: "STAFF_MANAGE",
  },
  {
    id: "users",
    label: "Users",
    description: "Login accounts, role assignment, MFA.",
    href: routes.users.list,
    icon: ShieldCheck,
    viewCapability: "STAFF_MANAGE",
    manageCapability: "USER_MANAGE",
  },
  {
    id: "imaging",
    label: "Imaging",
    description: "Radiology worklist, reads, critical findings.",
    href: routes.imaging.list,
    icon: ScanLine,
    viewCapability: "RADIOLOGY_VIEW",
    manageCapability: "RADIOLOGY_MANAGE",
  },
  {
    id: "laboratory",
    label: "Laboratory",
    description: "LIS queue, specimens, result entry, critical values.",
    href: routes.laboratory.list,
    icon: FlaskConical,
    viewCapability: "LABORATORY_VIEW",
    manageCapability: "LABORATORY_MANAGE",
  },
  {
    id: "pharmacy",
    label: "Pharmacy",
    description: "Verification, dispensing, MAR, warnings.",
    href: routes.pharmacy.list,
    icon: Pill,
    viewCapability: "PHARMACY_VIEW",
    manageCapability: "PHARMACY_MANAGE",
  },
  {
    id: "inventory",
    label: "Stock",
    description: "Supply stock, transfers, vendors, and purchase orders.",
    href: routes.inventory.list,
    icon: Boxes,
    viewCapability: "INVENTORY_VIEW",
    manageCapability: "INVENTORY_MANAGE",
  },
  {
    id: "insurance",
    label: "Insurance",
    description: "Eligibility, authorizations, claim adjudication.",
    href: routes.insurance.list,
    icon: Wallet,
    viewCapability: "INSURANCE_VIEW",
    manageCapability: "INSURANCE_MANAGE",
  },
  {
    id: "billing",
    label: "Billing",
    description: "Invoices, payments, A/R, refunds.",
    href: routes.billing.list,
    icon: Receipt,
    viewCapability: "BILLING_VIEW",
    manageCapability: "BILLING_MANAGE",
  },
  {
    id: "analytics",
    label: "Reports",
    description: "Daily operational and financial reports.",
    href: routes.analytics,
    icon: BarChart3,
    viewCapability: "ANALYTICS_VIEW",
  },
  {
    id: "audit",
    label: "Audit logs",
    description: "HIPAA-grade record of who did what when.",
    href: routes.auditLogs,
    icon: ShieldCheck,
    viewCapability: "AUDIT_LOGS_VIEW",
    manageCapability: "AUDIT_LOGS_MANAGE",
  },
  {
    id: "admin",
    label: "Administration",
    description: "Tenants, integrations, security defaults.",
    href: routes.admin.overview,
    icon: ShieldCheck,
    viewCapability: "ADMIN_SETTINGS_VIEW",
    manageCapability: "ADMIN_SETTINGS_MANAGE",
  },
];

/**
 * Role profile — operational metadata about a role that the UI uses for
 * landing-page selection, summaries, and the access-preview card.
 *
 * `risk` indicates how careful the workforce admin should be when assigning
 * this role:
 *   - "elevated": grants destructive, audit-relevant, or PHI-export powers
 *     beyond a single workflow (admin, billing, HR, audit).
 *   - "clinical":  grants direct PHI access in a clinical workflow.
 *   - "operational": no destructive scope beyond their immediate workflow.
 */
export interface RoleProfile {
  role: Role;
  /** Short label suitable for badges. */
  label: string;
  /** One-line role purpose, shown on profile cards and role registry. */
  summary: string;
  /** "Where this user lands when they log in". */
  defaultLanding: string;
  /** Compact list of modules central to this role's day. Drives the access
   *  preview without scanning the full capability matrix. */
  primaryModules: ModuleId[];
  /** Modules a user with this role can read but rarely needs to manage. */
  secondaryModules?: ModuleId[];
  risk: "elevated" | "clinical" | "operational";
  /** Surfaced on user-detail to prompt extra-care review. */
  elevatedNotes?: string;
}

export const ROLE_PROFILES: Record<Role, RoleProfile> = {
  [ROLES.ADMIN]: {
    role: ROLES.ADMIN,
    label: "Administrator",
    summary: "Organizes hospital operations, people, security, and system settings.",
    defaultLanding: routes.admin.overview,
    primaryModules: ["reception", "visits", "inpatient", "emergency", "surgery", "clinical", "billing", "inventory", "departments", "staff", "users", "analytics"],
    secondaryModules: [
      "reception",
      "patients",
      "appointments",
      "visits",
      "inpatient",
      "emergency",
      "surgery",
      "aiAssistant",
      "clinical",
      "imaging",
      "laboratory",
      "pharmacy",
      "inventory",
      "insurance",
      "billing",
      "analytics",
    ],
    risk: "elevated",
    elevatedNotes:
      "Can change roles, export PHI, terminate accounts, and view every patient record. Limit to system owners.",
  },
  [ROLES.DOCTOR]: {
    role: ROLES.DOCTOR,
    label: "Physician",
    summary: "Reviews assigned patients, visits, notes, orders, and results.",
    defaultLanding: routes.visits.list,
    primaryModules: ["patients", "visits", "clinical", "laboratory", "imaging", "inpatient"],
    secondaryModules: ["emergency", "surgery", "pharmacy", "aiAssistant"],
    risk: "clinical",
  },
  [ROLES.NURSE]: {
    role: ROLES.NURSE,
    label: "Nurse",
    summary: "Tracks assigned patients, vitals, tasks, medications, and handoffs.",
    defaultLanding: routes.inpatient.list,
    primaryModules: ["patients", "inpatient", "visits", "pharmacy", "clinical"],
    secondaryModules: ["emergency", "surgery", "laboratory", "imaging", "aiAssistant"],
    risk: "clinical",
  },
  [ROLES.RECEPTIONIST]: {
    role: ROLES.RECEPTIONIST,
    label: "Receptionist",
    summary: "Registers patients, checks arrivals in, manages waiting room flow, and checks basic insurance.",
    defaultLanding: routes.reception,
    primaryModules: ["reception", "patients", "appointments", "visits", "insurance"],
    risk: "operational",
  },
  [ROLES.FINANCE_STAFF]: {
    role: ROLES.FINANCE_STAFF,
    label: "Finance Staff",
    summary: "Handles billing, insurance balances, claims, payments, and denials.",
    defaultLanding: routes.billing.list,
    primaryModules: ["billing", "insurance"],
    secondaryModules: ["analytics", "aiAssistant"],
    risk: "elevated",
    elevatedNotes:
      "Can void invoices, refund payments, and export financial data. Subject to SOX-style review.",
  },
  [ROLES.BILLING_OFFICER]: {
    role: ROLES.BILLING_OFFICER,
    label: "Billing Officer",
    summary: "Works invoices, claims, payments, and denied bills.",
    defaultLanding: routes.billing.list,
    primaryModules: ["billing", "insurance"],
    secondaryModules: ["patients", "clinical", "analytics", "aiAssistant"],
    risk: "operational",
  },
  [ROLES.INSURANCE_OFFICER]: {
    role: ROLES.INSURANCE_OFFICER,
    label: "Insurance Officer",
    summary: "Checks eligibility, claims, authorizations, and denial follow-up.",
    defaultLanding: routes.insurance.list,
    primaryModules: ["insurance", "billing"],
    secondaryModules: ["patients", "clinical", "analytics", "aiAssistant"],
    risk: "operational",
  },
  [ROLES.LAB_TECHNICIAN]: {
    role: ROLES.LAB_TECHNICIAN,
    label: "Lab Technician",
    summary: "Runs lab orders, enters results, verifies values, and handles critical callbacks.",
    defaultLanding: routes.laboratory.list,
    primaryModules: ["laboratory"],
    secondaryModules: ["patients", "visits", "clinical"],
    risk: "clinical",
  },
  [ROLES.RADIOLOGY_TECHNICIAN]: {
    role: ROLES.RADIOLOGY_TECHNICIAN,
    label: "Radiology Technician",
    summary: "Works the imaging queue, schedule, acquisition, and study completion.",
    defaultLanding: routes.imaging.list,
    primaryModules: ["imaging"],
    secondaryModules: ["patients", "visits", "clinical"],
    risk: "clinical",
  },
  [ROLES.RADIOLOGIST]: {
    role: ROLES.RADIOLOGIST,
    label: "Radiologist",
    summary: "Reads imaging studies, finalizes reports, and handles critical findings.",
    defaultLanding: routes.imaging.list,
    primaryModules: ["imaging"],
    secondaryModules: ["patients", "visits", "clinical"],
    risk: "clinical",
  },
  [ROLES.PHARMACIST]: {
    role: ROLES.PHARMACIST,
    label: "Pharmacist",
    summary: "Reviews medication orders, warnings, dispensing, and pharmacy stock alerts.",
    defaultLanding: routes.pharmacy.list,
    primaryModules: ["pharmacy", "inventory"],
    secondaryModules: ["patients", "visits", "inpatient", "clinical"],
    risk: "clinical",
    elevatedNotes:
      "Can dispense scheduled controlled substances; subject to DEA audit. Witness signature required.",
  },
  [ROLES.INVENTORY_MANAGER]: {
    role: ROLES.INVENTORY_MANAGER,
    label: "Inventory Manager",
    summary: "Manages stock levels, transfers, purchase orders, and supply alerts.",
    defaultLanding: routes.inventory.list,
    primaryModules: ["inventory"],
    secondaryModules: ["pharmacy", "aiAssistant"],
    risk: "operational",
  },
  [ROLES.DEPARTMENT_MANAGER]: {
    role: ROLES.DEPARTMENT_MANAGER,
    label: "Department Manager",
    summary: "Reviews department patients, unit boards, stock, staff, and reports.",
    defaultLanding: routes.inpatient.list,
    primaryModules: ["inpatient", "emergency", "surgery", "inventory", "staff", "analytics"],
    secondaryModules: ["patients", "appointments", "visits", "clinical", "aiAssistant"],
    risk: "operational",
  },
  [ROLES.HR_STAFF]: {
    role: ROLES.HR_STAFF,
    label: "HR Staff",
    summary: "Staff records, department assignments, employment lifecycle.",
    defaultLanding: routes.staff.list,
    primaryModules: ["staff", "departments", "users"],
    risk: "elevated",
    elevatedNotes: "Can hire, terminate, and reassign staff. Workforce changes are audited.",
  },
};

/** Default landing page for a role, used by login redirect and the access preview. */
export function defaultLanding(role: Role | null | undefined): string {
  if (!role) return routes.dashboard;
  return defaultLandingForOperatingProfile(
    role,
    ROLE_PROFILES[role]?.defaultLanding ?? routes.dashboard,
  );
}

/** Returns the ordered module access strip for a role, with view/manage hints. */
export function moduleAccessForRole(role: Role | null | undefined) {
  if (!role) return [];
  const profile = ROLE_PROFILES[role];
  const primary = new Set(profile?.primaryModules ?? []);
  const secondary = new Set(profile?.secondaryModules ?? []);
  return MODULES.filter(
    (module) => hasCapability(role, module.viewCapability) || primary.has(module.id) || secondary.has(module.id),
  ).map((module) => {
    const canView = hasCapability(role, module.viewCapability);
    const canManage = module.manageCapability ? hasCapability(role, module.manageCapability) : false;
    const tier: "primary" | "secondary" | "none" = primary.has(module.id)
      ? "primary"
      : secondary.has(module.id)
      ? "secondary"
      : canView
      ? "secondary"
      : "none";
    return { module, canView, canManage, tier };
  });
}

/** Daily workspace projection after applying the active operating profile. */
export function dailyModuleAccessForRole(role: Role | null | undefined) {
  return moduleAccessForRole(role).filter(({ module }) =>
    moduleAllowedByOperatingProfile(role, module.id),
  );
}

/** Cheap summary used by the user-detail page and access preview cards. */
export function permissionSummary(role: Role | null | undefined) {
  if (!role) return { totalManageable: 0, totalReadable: 0, modules: [] as ModuleAccess[] };
  const allCapabilities = Object.keys(CAPABILITIES) as Capability[];
  const granted = allCapabilities.filter((capability) => hasCapability(role, capability));
  const manageable = granted.filter((capability) => /_MANAGE|_DELETE|_TAKE|_DISCHARGE|_TRIAGE|_BOOK|_REGISTER|_EDIT|_CANCEL/.test(capability)).length;
  const accessible = MODULES.filter((module) => hasCapability(role, module.viewCapability));
  return {
    totalManageable: manageable,
    totalReadable: granted.length,
    modules: accessible,
  };
}
