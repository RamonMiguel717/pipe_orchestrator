import { useSyncExternalStore } from "react";
import { getToken, hadAuthError, subscribe } from "./token";

export function useToken(): string | null {
  return useSyncExternalStore(subscribe, getToken, getToken);
}

export function useHadAuthError(): boolean {
  return useSyncExternalStore(subscribe, hadAuthError, hadAuthError);
}
