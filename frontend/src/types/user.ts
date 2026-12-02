import { type Locale } from "@/i18n";
import { type Role } from "@/lib/constants/roles";

import { type ID, type ISODateString } from "./common";

export type UserStatus = "active" | "invited" | "suspended" | "disabled";
export type UserShiftStatus = "on_duty" | "off_duty" | "on_break" | "on_leave";

export interface User {
  id: ID;
  name: string;
  email: string;
  role: Role;
  department?: string;
  /** Free-text job title, distinct from role. e.g. "Senior Cardiologist". */
  title?: string;
  status: UserStatus;
  /** Operational shift state, drives the staff sidebar pulse. */
  shiftStatus?: UserShiftStatus;
  lastLoginAt?: ISODateString;
  createdAt: ISODateString;
  mfaEnabled: boolean;
  /** Optional preferred locale; surfaces on profile + drives default UI. */
  languagePreference?: Locale;
}

export interface UserDto {
  id: ID;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: ISODateString;
  updated_at: ISODateString;
}

export interface UserCreatePayload {
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  password: string;
}
