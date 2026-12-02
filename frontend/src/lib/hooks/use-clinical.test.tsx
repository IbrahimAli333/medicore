import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { I18nProvider, useI18n } from "@/i18n";
import { clinicalApi } from "@/lib/api/clinical";
import { useClinicalDashboard } from "@/lib/hooks/use-clinical";

function LocaleClinicalProbe() {
  const { locale, setLocale } = useI18n();
  const dashboard = useClinicalDashboard();
  return (
    <div>
      <span data-testid="active-locale">{locale}</span>
      <span>{dashboard.data?.unsignedNotes ?? "loading"}</span>
      <button type="button" onClick={() => setLocale("az")}>az</button>
      <button type="button" onClick={() => setLocale("ru")}>ru</button>
    </div>
  );
}

describe("clinical locale stability", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        getItem: vi.fn(),
        setItem: vi.fn(),
        removeItem: vi.fn(),
        clear: vi.fn(),
      },
    });
  });

  it("keeps the authorized clinical query cached across locale changes", async () => {
    const dashboard = {
      activeOrders: 0,
      amendedNotes: 0,
      consultRequests: 0,
      dischargePlanning: 0,
      overdueCarePlans: 0,
      unsignedNotes: 3,
    };
    vi.spyOn(clinicalApi, "dashboard").mockResolvedValue(dashboard);
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: 60_000 } },
    });

    render(
      <I18nProvider>
        <QueryClientProvider client={queryClient}>
          <LocaleClinicalProbe />
        </QueryClientProvider>
      </I18nProvider>,
    );

    await waitFor(() => expect(screen.getByText("3")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "az" }));
    expect(screen.getByTestId("active-locale")).toHaveTextContent("az");
    fireEvent.click(screen.getByRole("button", { name: "ru" }));
    expect(screen.getByTestId("active-locale")).toHaveTextContent("ru");
    expect(clinicalApi.dashboard).toHaveBeenCalledTimes(1);
  });
});
