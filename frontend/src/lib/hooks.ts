import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

/** Programı değiştiren her işlemden sonra tüm cache'leri tazeler. */
export function useInvalidateAll() {
  const qc = useQueryClient();
  return useCallback(() => qc.invalidateQueries(), [qc]);
}
