export const BACKEND_MAX_PAGE_SIZE = 200;

export function clampBackendPageSize(pageSize: number): number {
  return Math.min(Math.max(Math.trunc(pageSize), 1), BACKEND_MAX_PAGE_SIZE);
}
