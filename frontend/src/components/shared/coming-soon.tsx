import { type LucideIcon } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils/cn";

interface ComingSoonProps {
  icon?: LucideIcon;
  title: string;
  description: string;
  /** Bullet list of features the module will ship with. */
  features?: string[];
  /** Optional callout text rendered as a chip below the description. */
  chip?: string;
  className?: string;
}

/**
 * Placeholder page used for modules whose backend is on the roadmap but not
 * yet implemented. Looks intentional rather than empty — gives stakeholders a
 * preview of scope and where data will land.
 */
export function ComingSoon({
  icon: Icon,
  title,
  description,
  features,
  chip = "Coming soon",
  className,
}: ComingSoonProps) {
  return (
    <Card className={cn("relative overflow-hidden", className)}>
      <div className="absolute inset-0 bg-grid opacity-10" aria-hidden />
      <div className="absolute inset-0 bg-radial-fade" aria-hidden />
      <CardContent className="relative flex flex-col items-start gap-4 p-8">
        {Icon ? (
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <Icon className="h-5 w-5" />
          </span>
        ) : null}
        <span className="inline-flex items-center rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-primary">
          {chip}
        </span>
        <div className="max-w-2xl space-y-2">
          <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
        {features && features.length > 0 ? (
          <ul className="grid grid-cols-1 gap-1.5 text-sm sm:grid-cols-2">
            {features.map((f) => (
              <li key={f} className="flex items-start gap-2 text-muted-foreground">
                <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-primary" />
                {f}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  );
}
