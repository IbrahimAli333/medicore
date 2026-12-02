import {
  Activity,
  FlaskConical,
  Stethoscope,
  Syringe,
  Video,
  type LucideIcon,
} from "lucide-react";

import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type AppointmentType } from "@/types/appointment";

const META: Record<
  AppointmentType,
  { icon: LucideIcon; labelKey: TranslationKey; tone: string }
> = {
  consultation: {
    icon: Stethoscope,
    labelKey: "appointment.type.consultation",
    tone: "text-primary bg-primary/10",
  },
  follow_up: {
    icon: Activity,
    labelKey: "appointment.type.follow_up",
    tone: "text-foreground bg-muted",
  },
  procedure: {
    icon: Syringe,
    labelKey: "appointment.type.procedure",
    tone: "text-warning bg-warning/10",
  },
  lab: { icon: FlaskConical, labelKey: "appointment.type.lab", tone: "text-success bg-success/10" },
  imaging: {
    icon: Activity,
    labelKey: "appointment.type.imaging",
    tone: "text-foreground bg-muted",
  },
  telehealth: {
    icon: Video,
    labelKey: "appointment.type.telehealth",
    tone: "text-primary bg-primary/10",
  },
};

export function AppointmentTypeBadge({ type }: { type: AppointmentType }) {
  const { t } = useI18n();
  const { icon: Icon, labelKey, tone } = META[type];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium",
        tone,
      )}
    >
      <Icon className="h-3 w-3" />
      {t(labelKey)}
    </span>
  );
}
