import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";
import { authApi } from "@/lib/api/auth";
import { hospitalsApi } from "@/lib/api/hospitals";

import { ChangePasswordForm } from "./change-password-form";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));

vi.mock("next/navigation", () => ({
  usePathname: () => "/change-password",
  useRouter: () => router,
}));

vi.mock("@/lib/api/auth", () => ({
  authApi: { changePassword: vi.fn() },
}));

vi.mock("@/lib/api/hospitals", () => ({
  hospitalsApi: { listMine: vi.fn() },
}));

const CURRENT = "Fake-Temp-Password-1";
const NEXT = "Fake-New-Password-2";

function renderForm() {
  const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <I18nProvider>
      <QueryClientProvider client={queryClient}>
        <ChangePasswordForm />
      </QueryClientProvider>
    </I18nProvider>,
  );
}

function fill(label: string | RegExp, value: string) {
  fireEvent.input(screen.getByLabelText(label), { target: { value } });
}

function fillForm({ current = CURRENT, next = NEXT, confirm = NEXT } = {}) {
  fill(/^Current password/, current);
  fill(/^New password/, next);
  fill(/^Confirm new password/, confirm);
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
}

describe("ChangePasswordForm", () => {
  beforeEach(() => {
    window.localStorage.clear();
    // These assertions are in English; pin it as the saved UI language.
    window.localStorage.setItem("hms_locale", "en");
    window.history.pushState({}, "", "/change-password?next=%2Fbilling");
    vi.mocked(hospitalsApi.listMine).mockResolvedValue([]);
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("requires the confirmation to match", async () => {
    renderForm();

    fillForm({ confirm: "Something-Else-3" });

    expect(await screen.findByText("The new passwords do not match")).toBeInTheDocument();
    expect(authApi.changePassword).not.toHaveBeenCalled();
  });

  it("requires a new password that differs from the current one", async () => {
    renderForm();

    fillForm({ next: CURRENT, confirm: CURRENT });

    expect(await screen.findByText("Choose a password different from the current one")).toBeInTheDocument();
    expect(authApi.changePassword).not.toHaveBeenCalled();
  });

  it("enforces the backend length limits", async () => {
    renderForm();

    fillForm({ next: "short", confirm: "short" });

    expect(await screen.findByText("Use between 8 and 128 characters")).toBeInTheDocument();
    expect(authApi.changePassword).not.toHaveBeenCalled();
  });

  it("changes the password and continues to the requested page", async () => {
    vi.mocked(authApi.changePassword).mockResolvedValue({
      id: "user-1",
      name: "Fake User",
      email: "fake.user@example.com",
      role: null,
      globalRole: "doctor",
      mfaEnabled: false,
      mustChangePassword: false,
    });
    renderForm();

    fillForm();

    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/billing"));
    expect(authApi.changePassword).toHaveBeenCalledWith({ currentPassword: CURRENT, newPassword: NEXT });
  });

  it("shows a wrong current password next to the field", async () => {
    vi.mocked(authApi.changePassword).mockRejectedValue({
      status: 400,
      message: "Current password is incorrect",
    });
    renderForm();

    fillForm();

    expect(await screen.findByText("The current password is incorrect")).toBeInTheDocument();
    expect(router.push).not.toHaveBeenCalled();
  });

  it.each([
    ["az", "Cari şifrə", "Şifrəni dəyiş"],
    ["ru", "Текущий пароль", "Сменить пароль"],
  ])("renders in %s", async (locale, currentLabel, submit) => {
    window.localStorage.setItem("hms_locale", locale);

    renderForm();

    expect(await screen.findByLabelText(new RegExp(`^${currentLabel}`))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: submit })).toBeInTheDocument();
  });
});
