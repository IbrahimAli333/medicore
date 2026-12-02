import { type ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { type Role } from "@/lib/constants/roles";

const VARIANT: Record<Role, ComponentProps<typeof Badge>["variant"]> = {
  admin: "default",
  doctor: "default",
  nurse: "muted",
  receptionist: "muted",
  finance_staff: "warning",
  billing_officer: "warning",
  insurance_officer: "success",
  lab_technician: "secondary",
  radiology_technician: "secondary",
  radiologist: "secondary",
  pharmacist: "success",
  inventory_manager: "outline",
  hr_staff: "muted",
  department_manager: "outline",
};

export function RoleBadge({ role }: { role: Role }) {
  const { t } = useI18n();
  return <Badge variant={VARIANT[role]}>{t(`role.${role}` as TranslationKey)}</Badge>;
}
