import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./client";

/** Um QueryClient por sessão autenticada: trocar o token descarta todo o cache. */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: (failureCount, error) => {
          if (error instanceof ApiError && error.status < 500) return false;
          return failureCount < 2;
        },
        refetchOnWindowFocus: false,
        staleTime: 5_000,
      },
    },
  });
}
