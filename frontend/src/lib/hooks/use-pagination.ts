import { useCallback, useState } from "react";

export interface PaginationState {
  page: number;
  pageSize: number;
}

export function usePagination(initial: PaginationState = { page: 1, pageSize: 25 }) {
  const [state, setState] = useState<PaginationState>(initial);

  const setPage = useCallback(
    (page: number) => setState((s) => ({ ...s, page: Math.max(1, page) })),
    [],
  );

  const setPageSize = useCallback(
    (pageSize: number) => setState({ page: 1, pageSize }),
    [],
  );

  const reset = useCallback(() => setState(initial), [initial]);

  return { ...state, setPage, setPageSize, reset };
}
