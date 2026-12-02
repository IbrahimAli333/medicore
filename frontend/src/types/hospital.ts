import { type Role } from "@/lib/constants/roles";

import { type ID } from "./common";

/**
 * A logical tenant in the system. A user can belong to multiple hospitals
 * (e.g. health-system admins) and the topbar switches the active one.
 */
export interface Hospital {
  id: ID;
  name: string;
  shortName: string;
  timezone: string;
  /** ISO 3166-1 alpha-2 (e.g. "US"). */
  country: string;
  isActive: boolean;
  role: Role;
  isDefault: boolean;
  membershipIsActive: boolean;
  staffCareSetting?: string;
  assignedModules: string[];
}
