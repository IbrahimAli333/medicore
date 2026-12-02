export const siteConfig = {
  name: process.env.NEXT_PUBLIC_APP_NAME ?? "MediCore",
  shortName: "MediCore",
  description:
    "MediCore — modern hospital management for receptionists, clinicians, and administrators.",
  version: "0.1.0",
} as const;

export type SiteConfig = typeof siteConfig;
