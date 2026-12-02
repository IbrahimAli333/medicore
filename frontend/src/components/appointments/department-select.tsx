"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useI18n } from "@/i18n";
import { type Department } from "@/types/department";

interface DepartmentSelectProps {
  id?: string;
  value?: string;
  onChange: (value: string) => void;
  departments: Department[];
  placeholder?: string;
}

/**
 * Department picker used by appointment booking and visit assignment. Pass in
 * `departments` (typically from `departmentsApi.list`) so this stays decoupled
 * from data-fetching concerns.
 */
export function DepartmentSelect({
  id,
  value,
  onChange,
  departments,
  placeholder,
}: DepartmentSelectProps) {
  const { t } = useI18n();
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id}>
        <SelectValue placeholder={placeholder ?? t("pages.appointments.selectDepartment")} />
      </SelectTrigger>
      <SelectContent>
        {departments
          .filter((d) => d.status === "active")
          .map((d) => (
            <SelectItem key={d.id} value={d.id}>
              <span className="flex flex-col">
                <span>{d.name}</span>
                <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
                  {d.code}
                </span>
              </span>
            </SelectItem>
          ))}
      </SelectContent>
    </Select>
  );
}
