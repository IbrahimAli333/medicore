import { cn } from "@/lib/utils/cn";

export type StatusTone =
  | "success"
  | "warning"
  | "destructive"
  | "primary"
  | "muted";

const TONE: Record<StatusTone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  destructive: "bg-destructive",
  primary: "bg-primary",
  muted: "bg-muted-foreground",
};

interface StatusDotProps {
  tone: StatusTone;
  pulse?: boolean;
  className?: string;
  label?: string;
}

/**
 * Small status indicator dot. Pair with a label for a chip-style status
 * display where a full Badge is too heavy.
 */
export function StatusDot({ tone, pulse, className, label }: StatusDotProps) {
  return (
    <span className={cn("inline-flex items-center gap-1.5", className)}>
      <span className="relative inline-flex h-2 w-2">
        {pulse ? (
          <span
            className={cn(
              "absolute inline-flex h-full w-full animate-ping rounded-full opacity-60",
              TONE[tone],
            )}
            aria-hidden
          />
        ) : null}
        <span
          className={cn("relative inline-flex h-2 w-2 rounded-full", TONE[tone])}
        />
      </span>
      {label ? <span className="text-xs">{label}</span> : null}
    </span>
  );
}
