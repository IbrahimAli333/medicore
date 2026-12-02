import {
  Activity,
  Ambulance,
  ArrowLeftRight,
  BarChart3,
  Bed,
  Bell,
  Building2,
  CalendarCheck,
  ClipboardCheck,
  ClipboardList,
  ClipboardPenLine,
  CreditCard,
  FileBadge,
  FileCheck2,
  FileText,
  FlaskConical,
  Boxes,
  LayoutDashboard,
  ListChecks,
  Pill,
  Receipt,
  ScanLine,
  Scissors,
  Search,
  Settings,
  ShieldCheck,
  Stethoscope,
  Syringe,
  UserPlus,
  Users,
  UsersRound,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import { routes } from "@/config/routes";
import {
  isClinicOperatingProfile,
  moduleAllowedByOperatingProfile,
  pathAllowedByOperatingProfile,
  type StaffAccessProfile,
} from "@/config/operating-profile";
import { type TranslationKey } from "@/i18n";
import { type Capability, hasCapability } from "@/lib/auth/permissions";

import { ROLES, type Role } from "./roles";

export interface NavItem {
  id?: string;
  label: string;
  labelKey?: TranslationKey;
  href: string;
  icon: LucideIcon;
  /** When omitted, the item is visible to every authenticated user. */
  roles?: Role[];
  capability?: Capability;
  badge?: string;
  badgeKey?: TranslationKey;
}

export interface NavSection {
  label: string;
  labelKey?: TranslationKey;
  items: NavItem[];
}

function item(
  id: string,
  label: string,
  labelKey: TranslationKey,
  href: string,
  icon: LucideIcon,
  capability?: Capability,
): NavItem {
  return { id, label, labelKey, href, icon, capability };
}

const navItems = {
  dashboard: item("dashboard", "Dashboard", "nav.dashboard", routes.dashboard, LayoutDashboard),
  reports: item("reports", "Reports", "nav.reports", routes.analytics, BarChart3, "ANALYTICS_VIEW"),
  notifications: item("notifications", "Notifications", "nav.notifications", routes.notifications, Bell, "NOTIFICATIONS_VIEW"),

  reception: item("reception", "Reception", "nav.reception", routes.reception, ClipboardList, "APPOINTMENTS_VIEW"),
  registerPatient: item("register-patient", "Register patient", "nav.registerPatient", routes.patients.new, UserPlus, "PATIENTS_MANAGE"),
  searchPatient: item("search-patient", "Search patient", "nav.searchPatient", routes.patients.list, Stethoscope, "PATIENTS_VIEW"),
  todaysAppointments: item("todays-appointments", "Today's appointments", "nav.todaysAppointments", routes.appointments.list, CalendarCheck, "APPOINTMENTS_VIEW"),
  checkInArrivals: item("check-in-arrivals", "Check-in / arrivals", "nav.checkInArrivals", routes.checkIn, ClipboardCheck, "APPOINTMENTS_VIEW"),
  globalReceptionSearch: item("global-reception-search", "Global search", "nav.globalReceptionSearch", routes.receptionSearch, Search, "PATIENTS_VIEW"),
  waitingRoom: item("waiting-room", "Waiting room", "nav.waitingRoom", routes.visits.list, Activity, "VISITS_VIEW"),
  insuranceCheck: item("insurance-check", "Insurance check", "nav.insuranceCheck", routes.insurance.list, CreditCard, "INSURANCE_VIEW"),

  patients: item("patients", "Patients", "nav.patients", routes.patients.list, Stethoscope, "PATIENTS_VIEW"),
  myPatients: item("my-patients", "My patients", "nav.myPatients", routes.patients.list, Stethoscope, "PATIENTS_VIEW"),
  assignedPatients: item("assigned-patients", "Assigned patients", "nav.assignedPatients", routes.patients.list, Stethoscope, "PATIENTS_VIEW"),
  appointments: item("appointments", "Appointments", "nav.appointments", routes.appointments.list, CalendarCheck, "APPOINTMENTS_VIEW"),
  visits: item("visits", "Visits", "nav.visits", routes.visits.list, Activity, "VISITS_VIEW"),
  outpatientSupport: item("outpatient-support", "Outpatient support", "nav.outpatientSupport", routes.visits.list, Activity, "VISITS_VIEW"),
  todaysVisits: item("todays-visits", "Today's visits", "nav.todaysVisits", routes.visits.list, Activity, "VISITS_VIEW"),
  inpatient: item("inpatient", "Inpatients", "nav.inpatient", routes.inpatient.list, Bed, "INPATIENT_VIEW"),
  inpatientPatients: item("inpatient-patients", "Inpatient patients", "nav.inpatientPatients", routes.inpatient.list, Bed, "INPATIENT_VIEW"),
  wardBedBoard: item("ward-bed-board", "Ward / bed board", "nav.wardBedBoard", routes.inpatient.bedBoard, Bed, "INPATIENT_VIEW"),
  emergency: item("emergency", "Emergency", "nav.emergency", routes.ed.list, Ambulance, "ED_VIEW"),
  surgery: item("surgery", "Surgery", "nav.surgery", routes.surgery.list, Scissors, "SURGERY_VIEW"),

  clinicalNotes: item("clinical-notes", "Clinical notes", "nav.clinicalNotes", routes.clinical.list, ClipboardPenLine, "CLINICAL_VIEW"),
  orders: item("orders", "Orders", "nav.orders", routes.clinical.list, ListChecks, "CLINICAL_VIEW"),
  labResults: item("lab-results", "Lab results", "nav.labResults", routes.laboratory.list, FlaskConical, "LABORATORY_VIEW"),
  imagingResults: item("imaging-results", "Imaging results", "nav.imagingResults", routes.imaging.list, ScanLine, "RADIOLOGY_VIEW"),
  vitals: item("vitals", "Vitals", "nav.vitals", routes.inpatient.list, Activity, "INPATIENT_VIEW"),
  tasks: item("tasks", "Tasks", "nav.tasks", routes.inpatient.list, ClipboardCheck, "INPATIENT_VIEW"),
  handoffs: item("handoffs", "Handoffs", "nav.handoffs", routes.clinical.list, FileText, "CLINICAL_VIEW"),
  draftHelper: item("draft-helper", "Draft helper", "nav.draftHelper", routes.aiAssistant, FileText, "AI_VIEW"),

  labOrders: item("lab-orders", "Lab orders", "nav.labOrders", routes.laboratory.orders, FlaskConical, "LABORATORY_VIEW"),
  resultEntry: item("result-entry", "Result entry", "nav.resultEntry", routes.laboratory.orders, ClipboardCheck, "LABORATORY_MANAGE"),
  criticalLab: item("critical-lab", "Critical results", "nav.criticalResults", `${routes.laboratory.orders}?flag=critical`, FileCheck2, "LABORATORY_VIEW"),
  imagingOrders: item("imaging-orders", "Imaging orders", "nav.imagingOrders", routes.imaging.orders, ScanLine, "RADIOLOGY_VIEW"),
  imagingSchedule: item("imaging-schedule", "Imaging schedule", "nav.imagingSchedule", routes.imaging.schedule, CalendarCheck, "RADIOLOGY_VIEW"),
  imagingReports: item("imaging-reports", "Reports", "nav.reports", routes.imaging.list, FileText, "RADIOLOGY_VIEW"),
  criticalFindings: item("critical-findings", "Critical findings", "nav.criticalFindings", routes.imaging.critical, FileCheck2, "RADIOLOGY_VIEW"),

  pharmacy: item("pharmacy", "Pharmacy", "nav.pharmacy", routes.pharmacy.list, Pill, "PHARMACY_VIEW"),
  medicationQueue: item("medication-queue", "Medication queue", "nav.medicationQueue", routes.pharmacy.orders, Pill, "PHARMACY_VIEW"),
  warnings: item("warnings", "Warnings", "nav.warnings", `${routes.pharmacy.orders}?queue=warning`, FileCheck2, "PHARMACY_VIEW"),
  dispense: item("dispense", "Dispense", "nav.dispense", routes.pharmacy.orders, Syringe, "PHARMACY_MANAGE"),
  mar: item("mar", "Medication administration", "nav.mar", routes.pharmacy.mar, Pill, "PHARMACY_VIEW"),
  pharmacyStockAlerts: item("pharmacy-stock-alerts", "Pharmacy stock alerts", "nav.pharmacyStockAlerts", routes.inventory.list, Boxes, "INVENTORY_VIEW"),

  billing: item("billing", "Billing", "nav.billing", routes.billing.list, Receipt, "BILLING_VIEW"),
  insurance: item("insurance", "Insurance", "nav.insurance", routes.insurance.list, Wallet, "INSURANCE_VIEW"),
  claims: item("claims", "Claims", "nav.claims", routes.insurance.claims, FileBadge, "INSURANCE_VIEW"),
  payments: item("payments", "Payments", "nav.payments", routes.billing.list, CreditCard, "BILLING_VIEW"),
  denials: item("denials", "Denials", "nav.denials", routes.insurance.claims, FileCheck2, "INSURANCE_VIEW"),

  stock: item("stock", "Stock", "nav.stock", routes.inventory.list, Boxes, "INVENTORY_VIEW"),
  stockTransfers: item("stock-transfers", "Stock transfers", "nav.stockTransfers", routes.inventory.transfers, ArrowLeftRight, "INVENTORY_VIEW"),
  purchaseOrders: item("purchase-orders", "Purchase orders", "nav.purchaseOrders", routes.inventory.purchaseOrders, ClipboardList, "INVENTORY_VIEW"),

  departments: item("departments", "Departments", "nav.departments", routes.departments.list, Building2, "DEPARTMENTS_VIEW"),
  staff: item("staff", "Staff", "nav.staff", routes.staff.list, UsersRound, "STAFF_VIEW"),
  users: item("users", "Users", "nav.users", routes.users.list, Users, "STAFF_MANAGE"),
  admin: item("admin", "Admin", "nav.admin", routes.admin.overview, ShieldCheck, "ADMIN_SETTINGS_VIEW"),
  auditLogs: item("audit-logs", "Audit logs", "nav.auditLogs", routes.auditLogs, ShieldCheck, "AUDIT_LOGS_VIEW"),
  settings: item("settings", "Settings", "nav.settings", routes.settings, Settings),
};

export const navigation: NavSection[] = [
  {
    label: "Operations",
    labelKey: "nav.operations",
    items: [
      navItems.dashboard,
      navItems.reception,
      navItems.visits,
      navItems.inpatient,
      navItems.emergency,
      navItems.surgery,
      navItems.notifications,
    ],
  },
  {
    label: "Clinical",
    labelKey: "nav.clinical",
    items: [
      navItems.patients,
      navItems.clinicalNotes,
      navItems.labResults,
      navItems.imagingResults,
      navItems.pharmacy,
      navItems.draftHelper,
    ],
  },
  {
    label: "Revenue",
    labelKey: "nav.revenue",
    items: [navItems.billing, navItems.insurance, navItems.claims, navItems.reports],
  },
  {
    label: "Stock",
    labelKey: "nav.inventory",
    items: [navItems.stock, navItems.stockTransfers, navItems.purchaseOrders],
  },
  {
    label: "Administration",
    labelKey: "nav.administration",
    items: [navItems.departments, navItems.staff, navItems.users],
  },
  {
    label: "System",
    labelKey: "nav.system",
    items: [navItems.admin, navItems.auditLogs, navItems.settings],
  },
];

const roleNavigation: Partial<Record<Role, NavSection[]>> = {
  [ROLES.ADMIN]: navigation,
  [ROLES.RECEPTIONIST]: [
    {
      label: "Front desk",
      labelKey: "nav.frontDesk",
      items: [
        navItems.registerPatient,
        navItems.searchPatient,
        navItems.globalReceptionSearch,
        navItems.todaysAppointments,
        navItems.checkInArrivals,
        navItems.waitingRoom,
        navItems.insuranceCheck,
      ],
    },
  ],
  [ROLES.DOCTOR]: [
    {
      label: "Doctor",
      labelKey: "nav.doctorWorkspace",
      items: [
        navItems.myPatients,
        navItems.todaysVisits,
        navItems.clinicalNotes,
        navItems.orders,
        navItems.labResults,
        navItems.imagingResults,
        navItems.inpatientPatients,
      ],
    },
    {
      label: "Specialty boards",
      labelKey: "nav.specialtyBoards",
      items: [navItems.emergency, navItems.surgery, navItems.draftHelper],
    },
  ],
  [ROLES.NURSE]: [
    {
      label: "Nursing",
      labelKey: "nav.nurseWorkspace",
      items: [
        navItems.assignedPatients,
        navItems.vitals,
        navItems.tasks,
        navItems.mar,
        navItems.wardBedBoard,
        navItems.handoffs,
      ],
    },
    {
      label: "Unit boards",
      labelKey: "nav.unitBoards",
      items: [navItems.emergency, navItems.surgery, navItems.draftHelper],
    },
  ],
  [ROLES.PHARMACIST]: [
    {
      label: "Pharmacy",
      labelKey: "nav.pharmacy",
      items: [navItems.medicationQueue, navItems.warnings, navItems.dispense, navItems.pharmacyStockAlerts],
    },
  ],
  [ROLES.FINANCE_STAFF]: [
    {
      label: "Finance",
      labelKey: "nav.finance",
      items: [navItems.billing, navItems.insurance, navItems.claims, navItems.payments, navItems.denials],
    },
  ],
  [ROLES.BILLING_OFFICER]: [
    {
      label: "Billing",
      labelKey: "nav.billing",
      items: [navItems.billing, navItems.claims, navItems.payments, navItems.denials],
    },
  ],
  [ROLES.INSURANCE_OFFICER]: [
    {
      label: "Insurance",
      labelKey: "nav.insurance",
      items: [navItems.insurance, navItems.claims, navItems.denials, navItems.billing],
    },
  ],
  [ROLES.LAB_TECHNICIAN]: [
    {
      label: "Laboratory",
      labelKey: "nav.laboratory",
      items: [navItems.labOrders, navItems.resultEntry, navItems.criticalLab, navItems.searchPatient],
    },
  ],
  [ROLES.RADIOLOGY_TECHNICIAN]: [
    {
      label: "Radiology",
      labelKey: "nav.imaging",
      items: [navItems.imagingOrders, navItems.imagingSchedule, navItems.criticalFindings, navItems.searchPatient],
    },
  ],
  [ROLES.RADIOLOGIST]: [
    {
      label: "Radiology",
      labelKey: "nav.imaging",
      items: [navItems.imagingOrders, navItems.imagingReports, navItems.criticalFindings, navItems.searchPatient],
    },
  ],
  [ROLES.INVENTORY_MANAGER]: [
    {
      label: "Stock",
      labelKey: "nav.inventory",
      items: [navItems.stock, navItems.stockTransfers, navItems.purchaseOrders, navItems.pharmacyStockAlerts],
    },
  ],
  [ROLES.DEPARTMENT_MANAGER]: [
    {
      label: "Department",
      labelKey: "nav.departmentWorkspace",
      items: [navItems.inpatient, navItems.emergency, navItems.surgery, navItems.stock, navItems.staff, navItems.reports],
    },
  ],
  [ROLES.HR_STAFF]: [
    {
      label: "Staff",
      labelKey: "nav.staff",
      items: [navItems.staff, navItems.departments, navItems.users],
    },
  ],
};

const clinicRoleNavigation: Partial<Record<Role, NavSection[]>> = {
  ...roleNavigation,
  [ROLES.ADMIN]: navigation,
  [ROLES.DOCTOR]: [
    {
      label: "Doctor",
      labelKey: "nav.doctorWorkspace",
      items: [
        navItems.myPatients,
        navItems.todaysVisits,
        navItems.clinicalNotes,
        navItems.orders,
        navItems.labResults,
        navItems.imagingResults,
        navItems.draftHelper,
      ],
    },
  ],
  [ROLES.NURSE]: [
    {
      label: "Nursing",
      labelKey: "nav.nurseWorkspace",
      items: [
        navItems.assignedPatients,
        navItems.outpatientSupport,
        navItems.mar,
        navItems.clinicalNotes,
        navItems.labResults,
        navItems.imagingResults,
        navItems.draftHelper,
      ],
    },
  ],
  [ROLES.DEPARTMENT_MANAGER]: [
    {
      label: "Department",
      labelKey: "nav.departmentWorkspace",
      items: [
        navItems.visits,
        navItems.stock,
        navItems.stockTransfers,
        navItems.staff,
        navItems.reports,
      ],
    },
  ],
};

export function filterNavForRole(
  sections: NavSection[],
  role: Role | null | undefined,
  access?: StaffAccessProfile | null,
): NavSection[] {
  const profileNavigation = isClinicOperatingProfile && !access ? clinicRoleNavigation : roleNavigation;
  const source = role ? profileNavigation[role] ?? sections : sections;
  return source
    .map((section) => ({
      ...section,
      items: section.items.filter(
        (navItem) =>
          moduleAllowedByOperatingProfile(role, navItem.id ?? "", access) &&
          pathAllowedByOperatingProfile(role, navItem.href, access) &&
          (!navItem.roles || (role && navItem.roles.includes(role))) &&
          (!navItem.capability || hasCapability(role, navItem.capability)),
      ),
    }))
    .filter((section) => section.items.length > 0);
}
