import { useEffect, useRef, useState } from "react";
import { describeError } from "./client";
import { streamSse, type SseEvent } from "./sse";

export type SseStatus = "idle" | "connecting" | "open" | "closed" | "error";

export interface UseSseResult {
  status: SseStatus;
  error: string | null;
}

/**
 * Mantém um fluxo SSE aberto enquanto `path` for uma string; `null` desliga.
 * O manipulador fica numa ref para não reconectar a cada render.
 */
export function useSse(path: string | null, onEvent: (event: SseEvent) => void): UseSseResult {
  const handler = useRef(onEvent);
  handler.current = onEvent;
  const [state, setState] = useState<UseSseResult>({ status: "idle", error: null });

  useEffect(() => {
    if (!path) {
      setState({ status: "idle", error: null });
      return;
    }
    const controller = new AbortController();
    setState({ status: "connecting", error: null });
    streamSse(path, {
      signal: controller.signal,
      onOpen: () => setState({ status: "open", error: null }),
      onEvent: (event) => handler.current(event),
      onClose: () => setState({ status: "closed", error: null }),
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setState({ status: "error", error: describeError(error) });
    });
    return () => controller.abort();
  }, [path]);

  return state;
}
