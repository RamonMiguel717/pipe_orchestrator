import { QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useMemo, type ReactNode } from "react";
import { createQueryClient } from "../api/queryClient";
import { ConnectScreen } from "./ConnectScreen";
import { useToken } from "./useToken";

/**
 * Só renderiza a aplicação com um token guardado. O cache de dados (QueryClient) é criado
 * por token: ao conectar com outro token, ou após um 401, nada do cache anterior sobrevive.
 */
export function AuthGate({ children }: { children: ReactNode }) {
  const token = useToken();
  const queryClient = useMemo(() => createQueryClient(), [token]);

  useEffect(() => () => queryClient.clear(), [queryClient]);

  if (!token) return <ConnectScreen />;
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}
