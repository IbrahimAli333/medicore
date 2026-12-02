"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { CriticalAlertBanner } from "@/components/notifications/critical-alert-banner";
import { ForbiddenState } from "@/components/shared/forbidden-state";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { canAccessPath } from "@/lib/auth/permissions";
import { changePasswordPath } from "@/lib/auth/return-route";
import { hospitalsApi } from "@/lib/api/hospitals";
import { SESSION_KEY, useLogout, useSession } from "@/lib/hooks/use-auth";
import { useAuthStore } from "@/store/auth-store";
import { hasActiveHospitalMembership, useHospitalStore } from "@/store/hospital-store";
import { useI18n } from "@/i18n";
import { type Hospital } from "@/types/hospital";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const pathname = usePathname();
  const clearAuth = useAuthStore((s) => s.clear);
  const storedUser = useAuthStore((s) => s.user);
  const currentHospital = useHospitalStore((s) => s.current);
  const setCurrentHospital = useHospitalStore((s) => s.setCurrent);
  const setAvailableHospitals = useHospitalStore((s) => s.setAvailable);
  const clearHospitals = useHospitalStore((s) => s.clear);
  const [redirectingToLogin, setRedirectingToLogin] = useState(false);
  const session = useSession();
  const logout = useLogout();
  const sessionUser = storedUser ?? session.data;
  const { t } = useI18n();
  const mustChangePassword = Boolean(sessionUser?.mustChangePassword);
  const hospitalsQuery = useQuery({
    queryKey: ["me", "hospitals"],
    queryFn: hospitalsApi.listMine,
    enabled: Boolean(sessionUser) && !mustChangePassword,
    staleTime: 5 * 60_000,
  });

  const hospitals: Hospital[] = hospitalsQuery.data ?? [];
  const activeHospitals = hospitals.filter(hasActiveHospitalMembership);
  const matchingCurrentHospital = currentHospital
    ? activeHospitals.find((hospital) => hospital.id === currentHospital.id)
    : undefined;
  const selectedHospital =
    matchingCurrentHospital ??
    activeHospitals.find((hospital) => hospital.isDefault) ??
    activeHospitals[0] ??
    null;
  const effectiveRole = selectedHospital?.role ?? null;
  const hospitalSelectionSyncing = Boolean(
    hospitalsQuery.data &&
      (
        selectedHospital?.id !== currentHospital?.id ||
        selectedHospital?.role !== currentHospital?.role ||
        selectedHospital?.membershipIsActive !== currentHospital?.membershipIsActive
      ),
  );

  const loginHref = useCallback(() => {
    const suffix = typeof window === "undefined" ? "" : window.location.search;
    const next = `${pathname}${suffix}`;
    return `${routes.login}?next=${encodeURIComponent(next)}`;
  }, [pathname]);

  const redirectToLogin = useCallback(() => {
    clearHospitals();
    clearAuth();
    setRedirectingToLogin(true);
    router.replace(loginHref());
  }, [clearAuth, clearHospitals, loginHref, router]);

  useEffect(() => {
    function handleUnauthorized() {
      redirectToLogin();
    }

    window.addEventListener("hms:auth-expired", handleUnauthorized);
    return () => window.removeEventListener("hms:auth-expired", handleUnauthorized);
  }, [redirectToLogin]);

  useEffect(() => {
    if (!session.isError) return;
    redirectToLogin();
  }, [redirectToLogin, session.isError]);

  useEffect(() => {
    if (!mustChangePassword) return;
    const suffix = typeof window === "undefined" ? "" : window.location.search;
    router.replace(changePasswordPath(`${pathname}${suffix}`));
  }, [mustChangePassword, pathname, router]);

  useEffect(() => {
    if (!session.isSuccess || session.data) return;
    redirectToLogin();
  }, [redirectToLogin, session.data, session.isSuccess]);

  useEffect(() => {
    if (!redirectingToLogin) return;
    const timeout = window.setTimeout(() => {
      window.location.assign(loginHref());
    }, 1500);

    return () => window.clearTimeout(timeout);
  }, [loginHref, redirectingToLogin]);

  useEffect(() => {
    if (!hospitalsQuery.data) return;
    setAvailableHospitals(hospitalsQuery.data);
    if (
      !selectedHospital ||
      selectedHospital.id !== currentHospital?.id ||
      selectedHospital.role !== currentHospital?.role ||
      selectedHospital.membershipIsActive !== currentHospital?.membershipIsActive
    ) {
      setCurrentHospital(selectedHospital ?? null);
      queryClient.setQueryData<typeof sessionUser | undefined>(SESSION_KEY, (user) =>
        user ? { ...user, role: selectedHospital?.role ?? null } : user,
      );
    }
  }, [
    currentHospital?.id,
    currentHospital?.membershipIsActive,
    currentHospital?.role,
    hospitalsQuery.data,
    queryClient,
    selectedHospital,
    setAvailableHospitals,
    setCurrentHospital,
  ]);

  const checkingSession =
    !sessionUser &&
    (session.isPending || session.isFetching || session.fetchStatus !== "idle");
  const checkingHospitals = Boolean(sessionUser) && (
    (hospitalsQuery.isPending && !currentHospital) || hospitalSelectionSyncing
  );

  if (checkingSession || checkingHospitals || redirectingToLogin || mustChangePassword || !sessionUser) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <div className="flex items-center gap-2 text-sm">
          <Loader2 className="h-4 w-4 animate-spin" />
          {redirectingToLogin
            ? t("auth.redirectingToLogin")
            : t("app.loadingSession")}
        </div>
      </div>
    );
  }

  if (hospitalsQuery.isError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background px-4 text-center">
        <div className="max-w-md space-y-3">
          <div className="space-y-2">
            <h1 className="text-lg font-semibold">{t("hospitalAccess.loadErrorTitle")}</h1>
            <p className="text-sm text-muted-foreground">
              {t("hospitalAccess.loadErrorDescription")}
            </p>
          </div>
          <Button type="button" variant="outline" onClick={() => hospitalsQuery.refetch()}>
            {t("common.retry")}
          </Button>
        </div>
      </div>
    );
  }

  if (!effectiveRole) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background px-4 text-center">
        <div className="max-w-md space-y-2">
          <h1 className="text-lg font-semibold">{t("hospitalAccess.noneTitle")}</h1>
          <p className="text-sm text-muted-foreground">
            {t("hospitalAccess.noneDescription")}
          </p>
        </div>
      </div>
    );
  }

  const effectiveUser = { ...sessionUser, role: effectiveRole };
  const allowedPath = canAccessPath(effectiveRole, pathname, selectedHospital);

  return (
    <div className="flex min-h-screen bg-background">
      <Sidebar role={effectiveRole} access={selectedHospital} className="hidden lg:flex" />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar user={effectiveUser} access={selectedHospital} onSignOut={() => logout.mutate()} />
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto w-full max-w-7xl space-y-6">
            <CriticalAlertBanner />
            {allowedPath ? children : <ForbiddenState />}
          </div>
        </main>
      </div>
    </div>
  );
}
