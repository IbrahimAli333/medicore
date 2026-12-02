/**
 * Shape returned by the FastAPI backend on error. Adjust here if your
 * backend uses a different envelope — every call site reads this once.
 */
export interface ApiErrorPayload {
  message?: string;
  detail?: string | Array<{ loc?: Array<string | number>; msg: string; type?: string }>;
  details?: Record<string, string[]> | string[];
  code?: string;
}
