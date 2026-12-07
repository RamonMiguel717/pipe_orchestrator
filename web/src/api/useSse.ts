import { useEffect, useRef, useState } from "react";
import { ApiError, describeError } from "./client";
import { streamSse, type SseEvent } from "./sse";

export type SseStatus = "idle" | "connecting" | "open" | "closed" | "error" | "reconnecting";

export interface UseSseResult {
  status: SseStatus;
  error: string | null;
}

export interface UseSseOptions {
  /**
   * Reabre o fluxo quando ele cai ou o servidor o encerra (ex.: servidor reiniciado, D-11), com espera
   * crescente entre as tentativas. Não tenta de novo em erro HTTP (401, 404...).
   */
  reconnect?: boolean;
  /** Chamado quando o fluxo volta depois de cair: o que aconteceu no intervalo não chegou como evento. */
  onReconnect?: () => void;
}

/** Espera antes da tentativa `attempt` (1, 2, 3...): 1 s, 2 s, 4 s, 8 s e depois 15 s. */
export function reconnectDelayMs(attempt: number): number {
  return Math.min(15_000, 1000 * 2 ** Math.max(0, attempt - 1));
}

/**
 * Mantém um fluxo SSE aberto enquanto `path` for uma string; `null` desliga.
 * O manipulador fica numa ref para não reconectar a cada render.
 */
export function useSse(
  path: string | null,
  onEvent: (event: SseEvent) => void,
  options: UseSseOptions = {},
): UseSseResult {
  const handler = useRef(onEvent);
  handler.current = onEvent;
  const reconnected = useRef(options.onReconnect);
  reconnected.current = options.onReconnect;
  const reconnect = options.reconnect ?? false;
  const [state, setState] = useState<UseSseResult>({ status: "idle", error: null });

  useEffect(() => {
    if (!path) {
      setState({ status: "idle", error: null });
      return;
    }
    const controller = new AbortController();
    let timer: number | null = null;
    let attempt = 0;
    let wasOpen = false;

    const retry = (error: string | null) => {
      attempt += 1;
      setState({ status: "reconnecting", error });
      timer = window.setTimeout(open, reconnectDelayMs(attempt));
    };

    function open() {
      timer = null;
      if (controller.signal.aborted) return;
      setState({ status: attempt === 0 ? "connecting" : "reconnecting", error: null });
      streamSse(path as string, {
        signal: controller.signal,
        onOpen: () => {
          if (wasOpen) reconnected.current?.();
          wasOpen = true;
          attempt = 0;
          setState({ status: "open", error: null });
        },
        onEvent: (event) => handler.current(event),
        onClose: () => {
          if (controller.signal.aborted) return;
          if (reconnect) retry(null);
          else setState({ status: "closed", error: null });
        },
      }).catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (reconnect && !(error instanceof ApiError)) retry(describeError(error));
        else setState({ status: "error", error: describeError(error) });
      });
    }

    open();
    return () => {
      controller.abort();
      if (timer != null) window.clearTimeout(timer);
    };
  }, [path, reconnect]);

  return state;
}
