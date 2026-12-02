import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ImagingCriticalFindingsPage from "@/app/(dashboard)/imaging/critical/page";
import { I18nProvider, useI18n } from "@/i18n";
import { useAcknowledgeCriticalFinding, useCriticalImagingFindings } from "@/lib/hooks/use-imaging";
import { ROLES } from "@/lib/constants/roles";
import { useAuthStore } from "@/store/auth-store";
import { type CriticalFindingSummary } from "@/types/imaging";

const useCriticalImagingFindingsMock = vi.hoisted(() => vi.fn());
const useAcknowledgeCriticalFindingMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/hooks/use-imaging", () => ({
  useAcknowledgeCriticalFinding: useAcknowledgeCriticalFindingMock,
  useCriticalImagingFindings: useCriticalImagingFindingsMock,
}));

const baseFinding: CriticalFindingSummary = {
  findingId: "finding-1",
  orderId: "order-1",
  orderNumber: "IMG-001",
  patientId: "patient-1",
  patientName: "Aysel Aliyeva",
  patientMrn: "SYN-PILOT-001",
  finding: "Acute stored finding",
  bodyPart: "Chest",
  notifiedTo: "Dr. Karimova",
  severity: "critical",
  modalityCode: "CT",
  orderingProviderName: "Dr. Karimova",
  communicatedAt: "2026-08-11T09:00:00Z",
  acknowledged: false,
};

function LocaleControls() {
  const { setLocale } = useI18n();
  return (
    <>
      <button type="button" onClick={() => setLocale("az")}>AZ</button>
      <button type="button" onClick={() => setLocale("ru")}>RU</button>
    </>
  );
}

describe("ImagingCriticalFindingsPage localization", () => {
  beforeEach(() => {
    const storage = new Map<string, string>();
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        getItem: (key: string) => storage.get(key) ?? null,
        setItem: (key: string, value: string) => storage.set(key, value),
        removeItem: (key: string) => storage.delete(key),
        clear: () => storage.clear(),
      },
    });
    useAuthStore.getState().clear();
    useAuthStore.getState().setUser({
      id: "radiologist-1",
      name: "Anar Mammadov",
      email: "anar.mammadov@medicore.dev",
      role: ROLES.RADIOLOGIST,
      globalRole: ROLES.RADIOLOGIST,
      mfaEnabled: false,
    });
    vi.mocked(useCriticalImagingFindings).mockReset();
    vi.mocked(useAcknowledgeCriticalFinding).mockReset();
    useCriticalImagingFindingsMock.mockReturnValue({
      data: [baseFinding, { ...baseFinding, findingId: "finding-2", acknowledged: true }],
      error: null,
      isError: false,
      isLoading: false,
      refetch: vi.fn(),
    });
    useAcknowledgeCriticalFindingMock.mockReturnValue({ isPending: false, mutateAsync: vi.fn() });
  });

  it("rerenders all interface copy in Azerbaijani and Russian without raw keys", async () => {
    const { container } = render(
      <I18nProvider>
        <LocaleControls />
        <ImagingCriticalFindingsPage />
      </I18nProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "AZ" }));
    expect(await screen.findByRole("heading", { name: "Kritik radiologiya tapıntıları" })).toBeInTheDocument();
    expect(screen.getByText("Təsdiq gözləyir")).toBeInTheDocument();
    expect(screen.getAllByText("Pasiyent").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Tapıntı").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Bildirilib").length).toBeGreaterThan(0);
    expect(screen.getByText("Zəng tələb olunur")).toBeInTheDocument();
    expect(container.textContent).not.toContain("pages.imaging.critical");
    expect(container.textContent).not.toContain("Critical imaging findings");

    fireEvent.click(screen.getByRole("button", { name: "RU" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Критические находки визуализации" })).toBeInTheDocument();
    });
    expect(screen.getByText("Ожидают подтверждения")).toBeInTheDocument();
    expect(screen.getAllByText("Пациент").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Находка").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Сообщено").length).toBeGreaterThan(0);
    expect(screen.getByText("Требуется звонок")).toBeInTheDocument();
    expect(container.textContent).not.toContain("pages.imaging.critical");
    expect(container.textContent).not.toContain("Critical imaging findings");
  });
});
