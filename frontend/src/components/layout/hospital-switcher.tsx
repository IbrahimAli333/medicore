"use client";

import { Building2, Check, ChevronsUpDown } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { hospitalsApi } from "@/lib/api/hospitals";
import { type SessionUser } from "@/lib/api/auth";
import { SESSION_KEY } from "@/lib/hooks/use-auth";
import { hasActiveHospitalMembership, useHospitalStore } from "@/store/hospital-store";
import { type Hospital } from "@/types/hospital";
import { useI18n } from "@/i18n";

interface HospitalSwitcherProps {
  initialHospitals?: Hospital[];
}

/**
 * Tenant selector shown in the topbar. Updates the global active-hospital so
 * every API call automatically scopes to the selection.
 */
export function HospitalSwitcher({ initialHospitals }: HospitalSwitcherProps) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const current = useHospitalStore((s) => s.current);
  const available = useHospitalStore((s) => s.available);
  const setCurrent = useHospitalStore((s) => s.setCurrent);
  const setAvailable = useHospitalStore((s) => s.setAvailable);
  const hospitalsQuery = useQuery({
    queryKey: ["me", "hospitals"],
    queryFn: hospitalsApi.listMine,
    staleTime: 5 * 60_000,
  });

  useEffect(() => {
    if (!hospitalsQuery.data && !initialHospitals) return;
    const hospitals: Hospital[] = hospitalsQuery.data ?? initialHospitals ?? [];
    setAvailable(hospitals);
    const selectableHospitals = hospitals.filter(hasActiveHospitalMembership);
    const matchingCurrent = current
      ? selectableHospitals.find((hospital) => hospital.id === current.id)
      : undefined;
    const selectedHospital =
      matchingCurrent ??
      selectableHospitals.find((hospital) => hospital.isDefault) ??
      selectableHospitals[0] ??
      null;
    if (
      selectedHospital?.id !== current?.id ||
      selectedHospital?.role !== current?.role ||
      selectedHospital?.membershipIsActive !== current?.membershipIsActive
    ) {
      setCurrent(selectedHospital);
    }
  }, [current, hospitalsQuery.data, initialHospitals, setAvailable, setCurrent]);

  if (!current) {
    return null;
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          className="h-9 gap-2 px-2 text-left"
          aria-label={t("layout.switchHospital")}
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Building2 className="h-3.5 w-3.5" />
          </span>
          <span className="hidden flex-col leading-tight sm:flex">
            <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
              {t("layout.hospital")}
            </span>
            <span className="text-sm font-medium">{current.shortName}</span>
          </span>
          <ChevronsUpDown className="h-3.5 w-3.5 text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="min-w-[16rem]">
        <DropdownMenuLabel>{t("layout.switchHospital")}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {available.filter(hasActiveHospitalMembership).map((h) => {
          const active = h.id === current.id;
          return (
            <DropdownMenuItem
              key={h.id}
              onSelect={() => {
                setCurrent(h);
                queryClient.setQueryData<SessionUser | undefined>(SESSION_KEY, (user) =>
                  user ? { ...user, role: h.role } : user,
                );
              }}
              className="flex items-start gap-2"
            >
              <Building2 className="mt-0.5 h-4 w-4 text-muted-foreground" />
              <div className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-sm font-medium">{h.name}</span>
                <span className="truncate text-[11px] text-muted-foreground">
                  {h.timezone}
                </span>
              </div>
              {active ? <Check className="h-4 w-4 text-primary" /> : null}
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
