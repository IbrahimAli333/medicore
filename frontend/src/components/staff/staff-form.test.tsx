import { render, screen } from "@testing-library/react";
import { type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { StaffForm } from "@/components/staff/staff-form";
import { useAuthStore } from "@/store/auth-store";

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("@/components/ui/select", () => ({
  Select: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SelectContent: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SelectItem: ({ children, value }: { children: ReactNode; value: string }) => (
    <div role="option" aria-selected={false} data-value={value}>
      {children}
    </div>
  ),
  SelectTrigger: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  SelectValue: () => null,
}));

describe("StaffForm roles", () => {
  it("includes the backend department manager role in the create form", () => {
    // Options follow the signed-in user's assignable roles; hr_staff may grant department_manager.
    useAuthStore.getState().setUser({
      id: "hr-1",
      name: "Fake HR",
      email: "hr@example.com",
      role: "hr_staff",
      globalRole: "hr_staff",
      mfaEnabled: false,
    });

    render(<StaffForm departments={[]} />);

    expect(screen.getByRole("option", { name: "role.department_manager" })).toBeInTheDocument();
  });
});
