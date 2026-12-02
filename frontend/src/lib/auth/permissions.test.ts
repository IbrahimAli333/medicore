import { describe, expect, it } from "vitest";

import { careSettingAllowedByOperatingProfile } from "@/config/operating-profile";
import { BACKEND_ROLE_PERMISSIONS, BACKEND_ROLES, type BackendPermission } from "./backend-permissions.generated";
import {
  CAPABILITY_ALIASES,
  CAPABILITY_PERMISSIONS,
  assignableRoles,
  canAccessPath,
  canManageAccountRole,
  hasBackendPermission,
  hasCapability,
} from "./permissions";
import { ALL_ROLES, ROLES } from "@/lib/constants/roles";

describe("permissions", () => {
  it("keeps frontend roles aligned with backend roles", () => {
    expect([...ALL_ROLES].sort()).toEqual([...BACKEND_ROLES].sort());
    expect(Object.keys(BACKEND_ROLE_PERMISSIONS).sort()).toEqual([...BACKEND_ROLES].sort());
  });

  it("derives backend-backed capabilities from backend role permissions", () => {
    for (const [capability, permission] of Object.entries(CAPABILITY_PERMISSIONS) as Array<
      [keyof typeof CAPABILITY_PERMISSIONS, BackendPermission]
    >) {
      for (const role of ALL_ROLES) {
        expect(hasCapability(role, capability)).toBe(hasBackendPermission(role, permission));
      }
    }
  });

  it("keeps frontend aliases attached to backend-backed capabilities", () => {
    for (const [capability, target] of Object.entries(CAPABILITY_ALIASES) as Array<
      [keyof typeof CAPABILITY_ALIASES, keyof typeof CAPABILITY_PERMISSIONS]
    >) {
      for (const role of ALL_ROLES) {
        expect(hasCapability(role, capability)).toBe(hasCapability(role, target));
      }
    }
  });

  it("allows admins through admin routes", () => {
    expect(hasCapability(ROLES.ADMIN, "ADMIN_SETTINGS_VIEW")).toBe(true);
    expect(canAccessPath(ROLES.ADMIN, "/admin/roles")).toBe(true);
  });

  it("keeps reception users out of admin settings", () => {
    expect(hasCapability(ROLES.RECEPTIONIST, "ADMIN_SETTINGS_VIEW")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/admin/roles")).toBe(false);
  });

  it("allows reception users into appointment scheduling without admin access", () => {
    expect(hasCapability(ROLES.RECEPTIONIST, "APPOINTMENTS_VIEW")).toBe(true);
    expect(hasCapability(ROLES.RECEPTIONIST, "APPOINTMENTS_MANAGE")).toBe(true);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/appointments")).toBe(true);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/appointments/new")).toBe(true);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/users")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/audit-logs")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/inventory")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/clinical")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/ed")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/inpatient")).toBe(false);
    expect(canAccessPath(ROLES.RECEPTIONIST, "/surgery")).toBe(false);
    expect(careSettingAllowedByOperatingProfile(ROLES.RECEPTIONIST, "emergency")).toBe(false);
    expect(careSettingAllowedByOperatingProfile(ROLES.RECEPTIONIST, "operating_room")).toBe(false);
    expect(careSettingAllowedByOperatingProfile(ROLES.RECEPTIONIST, "ambulator")).toBe(true);
    expect(careSettingAllowedByOperatingProfile(ROLES.ADMIN, "emergency")).toBe(true);
  });

  it("keeps workflow capabilities narrower than broad manage permissions", () => {
    expect(hasCapability(ROLES.DOCTOR, "VISIT_TAKE")).toBe(true);
    expect(hasCapability(ROLES.ADMIN, "VISIT_TAKE")).toBe(true);
    expect(hasCapability(ROLES.RECEPTIONIST, "VISIT_TAKE")).toBe(false);
    expect(hasCapability(ROLES.RECEPTIONIST, "VISIT_DISCHARGE")).toBe(false);

    expect(CAPABILITY_PERMISSIONS.CLAIM_SUBMIT).toBe("insurance.claim_submit");
    expect(hasBackendPermission(ROLES.BILLING_OFFICER, CAPABILITY_PERMISSIONS.CLAIM_SUBMIT)).toBe(true);
    expect(hasBackendPermission(ROLES.FINANCE_STAFF, CAPABILITY_PERMISSIONS.CLAIM_SUBMIT)).toBe(false);
    expect(hasCapability(ROLES.ADMIN, "CLAIM_SUBMIT")).toBe(true);
    expect(hasCapability(ROLES.BILLING_OFFICER, "CLAIM_SUBMIT")).toBe(true);
    expect(hasCapability(ROLES.INSURANCE_OFFICER, "CLAIM_SUBMIT")).toBe(true);
    expect(hasCapability(ROLES.FINANCE_STAFF, "INSURANCE_MANAGE")).toBe(true);
    expect(hasCapability(ROLES.FINANCE_STAFF, "CLAIM_SUBMIT")).toBe(false);
  });

  it("allows only matching specialty assignments into hospital boards", () => {
    const emergencyAccess = {
      assignedModules: ["emergency", "surgery"],
      staffCareSetting: "emergency",
    };
    const surgeryAccess = {
      assignedModules: ["surgery"],
      staffCareSetting: "operating_room",
    };
    const cardiologyAccess = {
      assignedModules: ["surgery"],
      staffCareSetting: "cardiology",
    };

    expect(canAccessPath(ROLES.DOCTOR, "/ed", emergencyAccess)).toBe(true);
    expect(canAccessPath(ROLES.DOCTOR, "/ed/board", emergencyAccess)).toBe(true);
    expect(canAccessPath(ROLES.DOCTOR, "/surgery", emergencyAccess)).toBe(false);
    expect(canAccessPath(ROLES.DOCTOR, "/surgery", surgeryAccess)).toBe(true);
    expect(canAccessPath(ROLES.DOCTOR, "/surgery/calendar", surgeryAccess)).toBe(true);
    expect(canAccessPath(ROLES.DOCTOR, "/ed", surgeryAccess)).toBe(false);
    expect(canAccessPath(ROLES.DOCTOR, "/surgery", cardiologyAccess)).toBe(false);
  });

  it("offers hr_staff only the roles the backend lets it assign", () => {
    expect(assignableRoles("hr_staff")).not.toContain("admin");
    expect(assignableRoles("hr_staff")).not.toContain("hr_staff");
    expect(assignableRoles("hr_staff")).toContain("doctor");
    expect(assignableRoles("admin")).toEqual(ALL_ROLES);
    expect(assignableRoles("doctor")).toEqual([]);
    expect(assignableRoles(null)).toEqual([]);
  });

  it("lets a role manage only accounts whose role it may assign", () => {
    expect(canManageAccountRole("hr_staff", "nurse")).toBe(true);
    expect(canManageAccountRole("hr_staff", "admin")).toBe(false);
    expect(canManageAccountRole("hr_staff", "hr_staff")).toBe(false);
    expect(canManageAccountRole("admin", "hr_staff")).toBe(true);
    expect(canManageAccountRole(undefined, "nurse")).toBe(false);
  });
});
