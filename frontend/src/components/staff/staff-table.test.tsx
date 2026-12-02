import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";
import { canManageAccountRole } from "@/lib/auth/permissions";
import { type Role } from "@/lib/constants/roles";
import { type Staff } from "@/types/staff";

import { StaffTable, manageableSelection } from "./staff-table";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

// The real menu only renders items once opened; list the action ids per row instead.
vi.mock("@/components/shared/row-actions", () => ({
  RowActions: ({ actions }: { actions: ({ id: string } | "separator")[] }) => (
    <ul data-testid="row-actions">
      {actions.filter((action) => action !== "separator").map((action) => (
        <li key={action.id}>{action.id}</li>
      ))}
    </ul>
  ),
}));

function member(id: string, role: Role): Staff {
  return {
    id,
    userId: `user-${id}`,
    firstName: "Fake",
    lastName: id,
    email: `${id}@example.com`,
    role,
    status: "active",
    shiftStatus: "off",
    employmentType: "full_time",
    hireDate: "2026-01-01",
  };
}

const staff = [member("admin", "admin"), member("peer", "hr_staff"), member("nurse", "nurse")];

function actionsFor(lastName: string): string[] {
  const row = screen.getByText(`Fake ${lastName}`).closest("tr");
  if (!row) throw new Error(`row ${lastName} not found`);
  return within(row as HTMLElement)
    .getAllByRole("listitem")
    .map((item) => item.textContent ?? "");
}

function renderTable(canManageRow?: (s: Staff) => boolean) {
  const handler = vi.fn();
  render(
    <I18nProvider>
      <StaffTable
        staff={staff}
        page={1}
        pageSize={25}
        total={staff.length}
        onPageChange={handler}
        onEdit={handler}
        onToggleSuspend={handler}
        onDelete={handler}
        canManageRow={canManageRow}
      />
    </I18nProvider>,
  );
}

describe("StaffTable row actions", () => {
  it("hides edit, suspend and delete on profiles hr_staff cannot manage", () => {
    renderTable((s) => canManageAccountRole("hr_staff", s.role));

    expect(actionsFor("admin")).toEqual(["open"]);
    expect(actionsFor("peer")).toEqual(["open"]);
    expect(actionsFor("nurse")).toEqual(["open", "edit", "toggle", "delete"]);
  });

  it("keeps every action for admins", () => {
    renderTable((s) => canManageAccountRole("admin", s.role));

    for (const name of ["admin", "peer", "nurse"]) {
      expect(actionsFor(name)).toEqual(["open", "edit", "toggle", "delete"]);
    }
  });

  it("defaults to showing the actions it was given", () => {
    renderTable();

    expect(actionsFor("admin")).toEqual(["open", "edit", "toggle", "delete"]);
  });
});

describe("bulk suspend and reinstate", () => {
  it("only act on selected rows the user may manage", () => {
    const selection = new Set(["admin", "peer", "nurse"]);

    const hrTargets = manageableSelection(staff, selection, (s) => canManageAccountRole("hr_staff", s.role));
    const adminTargets = manageableSelection(staff, selection, (s) => canManageAccountRole("admin", s.role));

    expect(hrTargets.map((s) => s.id)).toEqual(["nurse"]);
    expect(adminTargets.map((s) => s.id)).toEqual(["admin", "peer", "nurse"]);
    expect(manageableSelection(staff, new Set(["admin"]), (s) => canManageAccountRole("hr_staff", s.role))).toEqual([]);
  });
});
