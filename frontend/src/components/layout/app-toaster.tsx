"use client";

import { Toaster } from "sonner";

import { useI18n } from "@/i18n";

/** App-wide toast region, rendered inside I18nProvider so its label is localized. */
export function AppToaster() {
  const { t } = useI18n();

  return (
    <Toaster
      theme="dark"
      position="top-right"
      containerAriaLabel={t("notifications.title")}
      toastOptions={{
        classNames: {
          toast: "bg-surface-elevated border border-border text-foreground shadow-lg",
        },
      }}
    />
  );
}
