export type ID = string;
export type ISODateString = string;

export interface Paginated<T> {
  data: T[];
  page: number;
  pageSize: number;
  total: number;
  hasNext?: boolean;
  totalIsEstimated?: boolean;
}

export interface ApiError {
  status: number;
  message: string;
  details?: Record<string, string[]> | string[];
}

export interface ListParams {
  page?: number;
  pageSize?: number;
  search?: string;
  q?: string;
  skip?: number;
  limit?: number;
  sortBy?: string;
  sortDir?: "asc" | "desc";
}
