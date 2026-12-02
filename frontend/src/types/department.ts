import { type ID, type ISODateString } from "./common";
import { type CareSetting } from "./inventory";

export type DepartmentStatus = "active" | "paused" | "archived";

export interface DepartmentDto {
  id: ID;
  code: string;
  name: string;
  description?: string | null;
  is_active: boolean;
  is_deleted: boolean;
  care_setting?: CareSetting | null;
  created_by_id?: ID | null;
  updated_by_id?: ID | null;
  deleted_by_id?: ID | null;
  deleted_at?: ISODateString | null;
  created_at: ISODateString;
  updated_at: ISODateString;
}

export interface Department {
  id: ID;
  code: string;
  name: string;
  description?: string;
  parentId?: ID | null;
  /** Lead physician / department head, if assigned. */
  headStaffId?: ID;
  headStaffName?: string;
  location?: string;
  /** Inpatient capacity, when applicable. */
  bedCapacity?: number;
  bedsOccupied?: number;
  /** Staff currently rostered to this department. */
  staffCount?: number;
  status: DepartmentStatus;
  careSetting?: CareSetting;
  createdAt: ISODateString;
  updatedAt?: ISODateString;
  isActive?: boolean;
  isDeleted?: boolean;
}

export interface DepartmentCreatePayload {
  code: string;
  name: string;
  description?: string | null;
  care_setting?: CareSetting | null;
  is_active: boolean;
}

export type DepartmentUpdatePayload = Partial<DepartmentCreatePayload>;
