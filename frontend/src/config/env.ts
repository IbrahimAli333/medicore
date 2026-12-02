/**
 * Typed, validated env access. Keep `NEXT_PUBLIC_*` here and elsewhere only
 * fetch via this module — that way we get one source of truth for what is
 * required and what is optional.
 */
function required(name: string, value: string | undefined): string {
  if (!value || value.length === 0) {
    if (typeof window === "undefined") {
      throw new Error(`Missing required env var: ${name}`);
    }
  }
  return value ?? "";
}

export const env = {
  apiUrl: required(
    "NEXT_PUBLIC_API_URL",
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  ),
  appName: process.env.NEXT_PUBLIC_APP_NAME ?? "MediCore",
  appEnv: (process.env.NEXT_PUBLIC_APP_ENV ?? "development") as
    | "development"
    | "staging"
    | "production",
} as const;

export const isProd = env.appEnv === "production";
