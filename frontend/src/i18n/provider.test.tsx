import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { formatCurrency, formatDate, setFormattingLocale } from "@/lib/utils/format";

import { FALLBACK_LOCALE, INITIAL_LOCALE, resolveLocale } from "./locales";
import { I18nProvider, LOCALE_STORAGE_KEY, useI18n } from "./provider";

function Probe() {
  const { locale, t, setLocale } = useI18n();
  return (
    <div>
      <span data-testid="locale">{locale}</span>
      <span data-testid="signin">{t("auth.login.submit")}</span>
      <span data-testid="month">{formatDate("2026-03-05", "d MMMM yyyy")}</span>
      <button type="button" onClick={() => setLocale("en")}>
        switch
      </button>
    </div>
  );
}

describe("I18nProvider locale selection", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    setFormattingLocale(INITIAL_LOCALE);
  });

  it("starts new users in Azerbaijani but falls back to the English dictionary", () => {
    expect(INITIAL_LOCALE).toBe("az");
    expect(FALLBACK_LOCALE).toBe("en");
    expect(resolveLocale(null)).toBe("az");
    expect(resolveLocale("xx")).toBe("az");
  });

  it("renders Azerbaijani, sets <html lang> and does not persist the default", () => {
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );

    expect(screen.getByTestId("locale")).toHaveTextContent("az");
    expect(screen.getByTestId("signin")).toHaveTextContent("Daxil ol");
    expect(screen.getByTestId("month")).toHaveTextContent("5 Mart 2026");
    expect(document.documentElement.lang).toBe("az");
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toBeNull();
  });

  it("lets a saved locale win over the initial one", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "ru");

    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );

    expect(await screen.findByText("ru")).toBeInTheDocument();
    expect(document.documentElement.lang).toBe("ru");
  });

  it("persists an explicit choice and reformats dates and money", () => {
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );

    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "switch" }));
    });

    expect(screen.getByTestId("locale")).toHaveTextContent("en");
    expect(screen.getByTestId("month")).toHaveTextContent("5 March 2026");
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    expect(formatCurrency(1234.5)).toMatch(/1,234\.50/);
  });
});
