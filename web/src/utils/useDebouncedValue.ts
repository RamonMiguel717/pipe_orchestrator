import { useEffect, useState } from "react";

/** Devolve `value` só depois de `delayMs` sem mudanças (ex.: validar o cron enquanto a pessoa digita). */
export function useDebouncedValue<T>(value: T, delayMs = 350): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}
