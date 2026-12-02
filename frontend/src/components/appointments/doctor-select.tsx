"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useI18n } from "@/i18n";
import { type AppointmentProvider } from "@/types/appointment";
import { type ID } from "@/types/common";

interface DoctorSelectProps {
  id?: string;
  value?: string;
  onChange: (value: string) => void;
  doctors: AppointmentProvider[];
  /** Filter to a specific department. */
  departmentId?: ID;
  placeholder?: string;
  emptyLabel?: string;
}

/**
 * Doctor picker. Filters to active physicians and scopes to a department when one is given.
 */
export function DoctorSelect({
  id,
  value,
  onChange,
  doctors,
  departmentId,
  placeholder,
  emptyLabel,
}: DoctorSelectProps) {
  const { t } = useI18n();
  const visible = doctors.filter(
    (s) =>
      s.status === "active" &&
      s.role === "doctor" &&
      (!departmentId || s.departmentId === departmentId),
  );

  return (
    <Select value={value} onValueChange={onChange} disabled={visible.length === 0}>
      <SelectTrigger id={id}>
        <SelectValue
          placeholder={
            visible.length === 0
              ? emptyLabel ?? t("pages.appointments.noClinicians")
              : placeholder ?? t("pages.appointments.selectClinician")
          }
        />
      </SelectTrigger>
      <SelectContent>
        {visible.map((d) => (
          <SelectItem key={d.id} value={d.id}>
            <span className="flex flex-col">
              <span>
                {d.firstName} {d.lastName}
              </span>
              <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
                {d.title ?? d.role}
                {d.departmentName ? ` · ${d.departmentName}` : ""}
              </span>
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
