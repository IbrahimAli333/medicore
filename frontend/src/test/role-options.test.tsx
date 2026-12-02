import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type * as React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import UserDetailPage from "@/app/(dashboard)/users/[id]/page";
import { StaffForm } from "@/components/staff/staff-form";
import { I18nProvider } from "@/i18n";
import { type Role } from "@/lib/constants/roles";
import { useUser } from "@/lib/hooks/use-users";
import { useAuthStore } from "@/store/auth-store";

// Radix Select only renders its items once opened, which jsdom cannot do; render them flat.
vi.mock("@/components/ui/select", () => ({
  Select: ({ children, disabled }: { children: React.ReactNode; disabled?: boolean }) => (
    <div data-testid="select" data-disabled={disabled ? "true" : "false"}>
      {children}
    </div>
  ),
  SelectTrigger: ({ children, id }: { children: React.ReactNode; id?: string }) => <div id={id}>{children}</div>,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  SelectItem: ({ children, value }: { children: React.ReactNode; value: string }) => (
    <div role="option" aria-selected="false" data-value={value}>
      {children}
    </div>
  ),
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "target-1" }),
  usePathname: () => "/users/target-1",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

vi.mock("@/lib/hooks/use-users", () => ({
  useUser: vi.fn(),
  useUpdateUser: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useUserLoginFailures: () => ({ isLoading: false, isError: false, data: [] }),
}));

function signInAs(role: Role) {
  useAuthStore.getState().setUser({
    id: "viewer-1",
    name: "Fake Viewer",
    email: "viewer@example.com",
    role,
    globalRole: role,
    mfaEnabled: false,
  });
}

function wrap(node: React.ReactNode) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nProvider>
      <QueryClientProvider client={queryClient}>{node}</QueryClientProvider>
    </I18nProvider>,
  );
}

function roleOptionValues(container: HTMLElement): string[] {
  const roleSelect = container.querySelector("#role")?.closest('[data-testid="select"]') ?? container;
  return Array.from(roleSelect.querySelectorAll('[role="option"]')).map((node) => node.getAttribute("data-value") ?? "");
}

function mockTarget(role: Role) {
  vi.mocked(useUser).mockReturnValue({
    isLoading: false,
    isError: false,
    data: {
      id: "target-1",
      name: "Fake Target",
      email: "target@example.com",
      role,
      status: "active",
      createdAt: "2026-01-01T00:00:00Z",
      mfaEnabled: false,
    },
    refetch: vi.fn(),
  } as unknown as ReturnType<typeof useUser>);
}

function userPageRoleSelect(): HTMLElement {
  // The first select on the page is the role picker; the second is the language one.
  return screen.getAllByTestId("select")[0]!;
}

describe("role pickers only offer assignable roles", () => {
  beforeEach(() => {
    window.localStorage.clear();
    // These assertions are in English; pin it as the saved UI language.
    window.localStorage.setItem("hms_locale", "en");
    useAuthStore.getState().clear();
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("new staff account form hides admin and hr_staff from hr_staff", () => {
    signInAs("hr_staff");

    const { container } = wrap(<StaffForm mode="create" departments={[]} />);

    const values = roleOptionValues(container);
    expect(values).toContain("doctor");
    expect(values).not.toContain("admin");
    expect(values).not.toContain("hr_staff");
  });

  it("new staff account form offers every role to admins", () => {
    signInAs("admin");

    const { container } = wrap(<StaffForm mode="create" departments={[]} />);

    expect(roleOptionValues(container)).toEqual(expect.arrayContaining(["admin", "hr_staff", "doctor"]));
  });

  it("user page lets hr_staff re-role a clinician only among assignable roles", () => {
    signInAs("hr_staff");
    mockTarget("nurse");

    wrap(<UserDetailPage />);

    const select = userPageRoleSelect();
    const values = Array.from(select.querySelectorAll('[role="option"]')).map((node) => node.getAttribute("data-value"));
    expect(select.dataset.disabled).toBe("false");
    expect(values).toContain("doctor");
    expect(values).not.toContain("admin");
    expect(values).not.toContain("hr_staff");
  });

  it.each(["admin", "hr_staff"] as const)("user page locks the role of a %s account for hr_staff", (targetRole) => {
    signInAs("hr_staff");
    mockTarget(targetRole);

    wrap(<UserDetailPage />);

    const select = userPageRoleSelect();
    expect(select.dataset.disabled).toBe("true");
    expect(screen.getByText("Your role can't change this account's role.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Save role/ })).toBeDisabled();
  });

  it("user page shows failed sign-ins to admins only", () => {
    mockTarget("nurse");
    signInAs("hr_staff");
    const hrView = wrap(<UserDetailPage />);
    expect(screen.queryByText("Failed sign-in attempts")).not.toBeInTheDocument();
    hrView.unmount();

    signInAs("admin");
    wrap(<UserDetailPage />);
    expect(screen.getByText("Failed sign-in attempts")).toBeInTheDocument();
  });
});
