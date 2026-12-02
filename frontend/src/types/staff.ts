import { type Role } from "@/lib/constants/roles";

import { type ID, type ISODateString } from "./common";
import { type UserCreatePayload } from "./user";

export type StaffStatus = "active" | "on_leave" | "suspended" | "terminated";
export type EmploymentType = "full_time" | "part_time" | "contract" | "locum";
export type ShiftStatus = "off" | "on_duty" | "break" | "on_call";

export interface Staff {
  id: ID;
  /** Linked user account (auth identity). */
  userId: ID;
  employeeId?: string;
  firstName: string;
  lastName: string;
  email: string;
  phone?: string;
  role: Role;
  /** Display title — e.g. "Charge Nurse", "Resident". */
  title?: string;
  /** Primary department assignment. */
  departmentId?: ID;
  departmentName?: string;
  /** Additional rostered departments. */
  secondaryDepartmentIds?: ID[];
  /** Professional licence (NPI in the US). */
  licenceNumber?: string;
  specialties?: string[];
  status: StaffStatus;
  shiftStatus: ShiftStatus;
  employmentType: EmploymentType;
  hireDate: ISODateString;
  avatarUrl?: string;
}

export interface StaffUserDto {
  id: ID;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface StaffDepartmentDto {
  id: ID;
  code: string;
  name: string;
}

export interface StaffProfileDto {
  id: ID;
  user_id: ID;
  department_id?: ID | null;
  title?: string | null;
  specialization?: string | null;
  employee_id: string;
  phone?: string | null;
  emergency_contact?: string | null;
  hire_date?: ISODateString | null;
  status: StaffStatus;
  is_active: boolean;
  created_by_id?: ID | null;
  updated_by_id?: ID | null;
  created_at: ISODateString;
  updated_at: ISODateString;
  user: StaffUserDto;
  department?: StaffDepartmentDto | null;
  module_assignments?: StaffModuleAssignmentDto[];
  patient_assignments?: StaffPatientAssignmentDto[];
}

export interface StaffModuleAssignmentDto {
  id: ID;
  staff_profile_id: ID;
  module_key: string;
  is_active: boolean;
  assigned_by_id?: ID | null;
  created_at: ISODateString;
  updated_at: ISODateString;
}

export interface StaffPatientAssignmentDto {
  id: ID;
  staff_profile_id: ID;
  patient_id: ID;
  relationship_type: string;
  is_active: boolean;
  starts_at?: ISODateString | null;
  ends_at?: ISODateString | null;
  created_by_id?: ID | null;
  updated_by_id?: ID | null;
  created_at: ISODateString;
  updated_at: ISODateString;
}

export interface StaffCreatePayload {
  user_id: ID;
  department_id?: ID | null;
  title?: string | null;
  specialization?: string | null;
  employee_id: string;
  phone?: string | null;
  emergency_contact?: string | null;
  hire_date?: ISODateString | null;
  status: StaffStatus;
  is_active?: boolean;
}

export type StaffAccountProfilePayload = Omit<StaffCreatePayload, "user_id">;

export interface StaffAccountCreatePayload {
  user: UserCreatePayload;
  profile: StaffAccountProfilePayload;
}

export type StaffUpdatePayload = Partial<
  Omit<StaffCreatePayload, "user_id">
>;
