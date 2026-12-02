export const ROLES = {
  ADMIN: "admin",
  DOCTOR: "doctor",
  NURSE: "nurse",
  RECEPTIONIST: "receptionist",
  FINANCE_STAFF: "finance_staff",
  BILLING_OFFICER: "billing_officer",
  INSURANCE_OFFICER: "insurance_officer",
  LAB_TECHNICIAN: "lab_technician",
  RADIOLOGY_TECHNICIAN: "radiology_technician",
  RADIOLOGIST: "radiologist",
  PHARMACIST: "pharmacist",
  INVENTORY_MANAGER: "inventory_manager",
  HR_STAFF: "hr_staff",
  DEPARTMENT_MANAGER: "department_manager",
} as const;

export type Role = (typeof ROLES)[keyof typeof ROLES];

export const ROLE_LABELS: Record<Role, string> = {
  admin: "Administrator",
  doctor: "Physician",
  nurse: "Nurse",
  receptionist: "Receptionist",
  finance_staff: "Finance Staff",
  billing_officer: "Billing Officer",
  insurance_officer: "Insurance Officer",
  lab_technician: "Lab Technician",
  radiology_technician: "Radiology Technician",
  radiologist: "Radiologist",
  pharmacist: "Pharmacist",
  inventory_manager: "Inventory Manager",
  hr_staff: "HR Staff",
  department_manager: "Department Manager",
};

export const ALL_ROLES: Role[] = Object.values(ROLES);
