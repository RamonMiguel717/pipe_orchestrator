import { useCallback, useEffect, useRef } from "react";
import type { SseEvent } from "./sse";
import { useSse, type UseSseResult } from "./useSse";

/**
 * Escuta um fluxo SSE (ex.: `/events?pipeline=…`) e chama `onRefresh(kinds)` quando chegam eventos
 * dos tipos pedidos. Rajadas (vários `run.state` seguidos) viram uma única chamada a cada `delayMs`.
 */
export function useLiveRefresh(
  path: string | null,
  kinds: readonly string[],
  onRefresh: (kinds: Set<string>) => void,
  delayMs = 400,
): UseSseResult {
  const pending = useRef<Set<string>>(new Set());
  const timer = useRef<number | null>(null);
  const callback = useRef(onRefresh);
  callback.current = onRefresh;
  const wanted = kinds.join("|");

  useEffect(
    () => () => {
      if (timer.current != null) window.clearTimeout(timer.current);
    },
    [],
  );

  const onEvent = useCallback(
    (event: SseEvent) => {
      if (!wanted.split("|").includes(event.event)) return;
      pending.current.add(event.event);
      if (timer.current != null) return;
      timer.current = window.setTimeout(() => {
        timer.current = null;
        const batch = pending.current;
        pending.current = new Set();
        callback.current(batch);
      }, delayMs);
    },
    [wanted, delayMs],
  );

  // D-11: se o servidor reiniciar, o fluxo volta sozinho; o que mudou no intervalo é relido de uma vez
  const onReconnect = useCallback(() => callback.current(new Set(wanted.split("|"))), [wanted]);
  return useSse(path, onEvent, { reconnect: true, onReconnect });
}
