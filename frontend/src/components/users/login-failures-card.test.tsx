import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";
import { usersApi } from "@/lib/api/users";

import { LoginFailuresCard } from "./login-failures-card";

vi.mock("@/lib/api/users", () => ({
  usersApi: { loginFailures: vi.fn() },
}));

function renderCard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nProvider>
      <QueryClientProvider client={queryClient}>
        <LoginFailuresCard userId="user-1" />
      </QueryClientProvider>
    </I18nProvider>,
  );
}

const recent = new Date(Date.now() - 5 * 60_000).toISOString();

describe("LoginFailuresCard", () => {
  beforeEach(() => {
    window.localStorage.clear();
    // These assertions are in English; pin it as the saved UI language.
    window.localStorage.setItem("hms_locale", "en");
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("lists failed sign-ins with their reason and source address", async () => {
    vi.mocked(usersApi.loginFailures).mockResolvedValue([
      { id: "f-2", occurredAt: recent, reason: "rate_limited", ipAddress: "192.0.2.10", userAgent: null },
      { id: "f-1", occurredAt: recent, reason: "invalid_password", ipAddress: null, userAgent: "fake/1" },
    ]);

    renderCard();

    expect(await screen.findByText("Blocked: too many attempts")).toBeInTheDocument();
    expect(screen.getByText("Wrong password")).toBeInTheDocument();
    expect(screen.getByText(/from 192\.0\.2\.10/)).toBeInTheDocument();
    expect(usersApi.loginFailures).toHaveBeenCalledWith("user-1");
  });

  it("says when nothing was recorded", async () => {
    vi.mocked(usersApi.loginFailures).mockResolvedValue([]);

    renderCard();

    expect(await screen.findByText("No failed sign-in attempts recorded.")).toBeInTheDocument();
  });

  it("shows an error instead of an empty list when loading fails", async () => {
    vi.mocked(usersApi.loginFailures).mockRejectedValue({ status: 500, message: "boom" });

    renderCard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Failed sign-in attempts could not be loaded.");
  });

  it.each([
    ["az", "Yanlış şifrə"],
    ["ru", "Неверный пароль"],
  ])("renders reasons in %s", async (locale, label) => {
    window.localStorage.setItem("hms_locale", locale);
    vi.mocked(usersApi.loginFailures).mockResolvedValue([
      { id: "f-1", occurredAt: recent, reason: "invalid_password", ipAddress: null, userAgent: null },
    ]);

    renderCard();

    expect(await screen.findByText(label)).toBeInTheDocument();
  });
});
