import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import DashboardLayout from "@/app/(dashboard)/layout";
import { I18nProvider } from "@/i18n";
import { authApi } from "@/lib/api/auth";
import { hospitalsApi } from "@/lib/api/hospitals";
import { useAuthStore } from "@/store/auth-store";
import { useHospitalStore } from "@/store/hospital-store";

const router = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => router,
}));

vi.mock("@/lib/api/auth", () => ({
  authApi: {
    me: vi.fn(),
    logout: vi.fn(),
  },
}));

vi.mock("@/lib/api/hospitals", () => ({
  hospitalsApi: {
    listMine: vi.fn(),
  },
}));

function renderDashboardLayout() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <I18nProvider>
      <QueryClientProvider client={queryClient}>
        <DashboardLayout>
          <div>Dashboard content</div>
        </DashboardLayout>
      </QueryClientProvider>
    </I18nProvider>,
  );
}

describe("DashboardLayout hospital access loading", () => {
  beforeEach(() => {
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        // These assertions are in English; pin it as the saved UI language.
        getItem: vi.fn((key: string) => (key === "hms_locale" ? "en" : null)),
        setItem: vi.fn(),
        removeItem: vi.fn(),
        clear: vi.fn(),
      },
    });
    useHospitalStore.getState().clear();
    useAuthStore.getState().clear();
    vi.mocked(authApi.me).mockResolvedValue({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: null,
      globalRole: "admin",
      mfaEnabled: false,
    });
    vi.mocked(hospitalsApi.listMine).mockRejectedValue(new Error("network unavailable"));
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("sends users with a temporary password to the change password screen", async () => {
    vi.mocked(authApi.me).mockResolvedValue({
      id: "user-1",
      name: "Scoped User",
      email: "scoped@example.com",
      role: null,
      globalRole: "doctor",
      mfaEnabled: false,
      mustChangePassword: true,
    });

    renderDashboardLayout();

    await vi.waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/change-password?next=%2Fdashboard"),
    );
    expect(hospitalsApi.listMine).not.toHaveBeenCalled();
    expect(screen.queryByText("Dashboard content")).not.toBeInTheDocument();
  });

  it("shows a retryable load error instead of no-access copy when /me/hospitals fails", async () => {
    renderDashboardLayout();

    expect(await screen.findByText("Hospital access could not be loaded")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    expect(screen.queryByText("No active hospital access")).not.toBeInTheDocument();
  });
});
