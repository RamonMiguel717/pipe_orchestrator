/**
 * Server-Sent Events sobre fetch.
 * O EventSource do navegador não envia cabeçalhos, e a API exige Authorization: Bearer;
 * por isso o fluxo é lido com um ReadableStream e um parser próprio do formato text/event-stream.
 */
import { API_BASE, ApiError, authHeaders, handleUnauthorized } from "./client";

export interface SseEvent {
  /** Último valor de `id:` visto neste evento (ou no fluxo), se houver. */
  id: string | null;
  /** Nome do evento (`event:`); "message" quando ausente. */
  event: string;
  /** Linhas de `data:` unidas por "\n". */
  data: string;
}

interface Pending {
  id: string | null;
  event: string;
  data: string[];
  hasData: boolean;
}

function emptyPending(): Pending {
  return { id: null, event: "", data: [], hasData: false };
}

/**
 * Parser incremental: aceita pedaços arbitrários (inclusive no meio de uma linha) e devolve
 * os eventos completos encontrados. Comentários (linhas começando com ":") são ignorados.
 */
export class SseParser {
  private buffer = "";
  private pending: Pending = emptyPending();
  private lastEventId: string | null = null;

  feed(chunk: string): SseEvent[] {
    this.buffer += chunk;
    const events: SseEvent[] = [];
    // normaliza CRLF / CR para LF e processa só linhas completas
    let index: number;
    while ((index = this.indexOfLineEnd()) !== -1) {
      let line = this.buffer.slice(0, index);
      let skip = 1;
      if (this.buffer[index] === "\r" && this.buffer[index + 1] === "\n") skip = 2;
      this.buffer = this.buffer.slice(index + skip);
      if (line.endsWith("\r")) line = line.slice(0, -1);
      const event = this.processLine(line);
      if (event) events.push(event);
    }
    return events;
  }

  /** Encerra o fluxo: um evento incompleto sem linha em branco final é descartado (como no navegador). */
  end(): SseEvent[] {
    const events: SseEvent[] = [];
    if (this.buffer.length > 0) {
      const line = this.buffer;
      this.buffer = "";
      const event = this.processLine(line);
      if (event) events.push(event);
    }
    this.pending = emptyPending();
    return events;
  }

  private indexOfLineEnd(): number {
    const lf = this.buffer.indexOf("\n");
    const cr = this.buffer.indexOf("\r");
    if (lf === -1) {
      // um CR solto no fim do buffer pode ser metade de um CRLF: espera o próximo pedaço
      if (cr === -1 || cr === this.buffer.length - 1) return -1;
      return cr;
    }
    if (cr === -1) return lf;
    return Math.min(lf, cr);
  }

  private processLine(line: string): SseEvent | null {
    if (line === "") return this.dispatch();
    if (line.startsWith(":")) return null; // comentário / heartbeat
    const colon = line.indexOf(":");
    let field: string;
    let value: string;
    if (colon === -1) {
      field = line;
      value = "";
    } else {
      field = line.slice(0, colon);
      value = line.slice(colon + 1);
      if (value.startsWith(" ")) value = value.slice(1);
    }
    switch (field) {
      case "event":
        this.pending.event = value;
        break;
      case "data":
        this.pending.data.push(value);
        this.pending.hasData = true;
        break;
      case "id":
        if (!value.includes("\0")) {
          this.pending.id = value;
          this.lastEventId = value;
        }
        break;
      case "retry":
      default:
        break; // ignorado
    }
    return null;
  }

  private dispatch(): SseEvent | null {
    const pending = this.pending;
    this.pending = emptyPending();
    if (!pending.hasData && pending.event === "") return null;
    return {
      id: pending.id ?? this.lastEventId,
      event: pending.event || "message",
      data: pending.data.join("\n"),
    };
  }
}

export interface StreamOptions {
  signal: AbortSignal;
  onEvent: (event: SseEvent) => void;
  onOpen?: () => void;
  /** Chamado quando o servidor fecha o fluxo normalmente. */
  onClose?: () => void;
  lastEventId?: string | null;
}

/**
 * Abre `GET /api/v1{path}` como fluxo SSE autenticado e chama onEvent para cada evento.
 * Resolve quando o servidor encerra o fluxo; rejeita em erro HTTP (inclusive 401, que também
 * limpa o token). Abortar o `signal` encerra silenciosamente.
 */
export async function streamSse(path: string, options: StreamOptions): Promise<void> {
  const headers = authHeaders({ Accept: "text/event-stream", "Cache-Control": "no-cache" });
  if (options.lastEventId) headers.set("Last-Event-ID", options.lastEventId);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { headers, signal: options.signal });
  } catch (error) {
    if (options.signal.aborted) return;
    throw error;
  }
  handleUnauthorized(res);
  if (!res.ok) {
    let message = res.statusText;
    let code = `http_${res.status}`;
    try {
      const body = (await res.json()) as { error?: { code?: string; message?: string } };
      message = body.error?.message ?? message;
      code = body.error?.code ?? code;
    } catch {
      // corpo não é JSON
    }
    throw new ApiError(res.status, code, message);
  }
  if (!res.body) throw new Error("stream sem corpo");
  options.onOpen?.();
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseParser();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const text = decoder.decode(value, { stream: true });
      for (const event of parser.feed(text)) options.onEvent(event);
    }
    const tail = decoder.decode();
    const rest = tail ? parser.feed(tail) : [];
    for (const event of [...rest, ...parser.end()]) options.onEvent(event);
    options.onClose?.();
  } catch (error) {
    if (options.signal.aborted) return;
    throw error;
  } finally {
    try {
      reader.releaseLock();
    } catch {
      // já liberado
    }
  }
}
