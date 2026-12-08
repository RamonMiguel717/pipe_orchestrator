import { useCallback, useEffect, useRef, useState } from "react";
import { logStreamPath } from "../api/client";
import type { SseEvent } from "../api/sse";
import { isTerminal, type TaskRunOut } from "../api/types";
import { useSse } from "../api/useSse";
import { stateLabel, t } from "../i18n";
import { attemptChipLabel, attemptDurationText } from "../utils/attempts";

interface Props {
  runId: string;
  task: TaskRunOut;
  attempt: number;
  onSelectAttempt?: (number: number) => void;
  /** Run ainda em andamento: durações de tentativas abertas contam até agora. */
  live?: boolean;
}

function splitLines(text: string): string[] {
  if (!text) return [];
  const lines = text.split(/\r?\n/);
  if (lines.length > 0 && lines[lines.length - 1] === "") lines.pop();
  return lines;
}

/**
 * Visualizador de logs de uma tentativa: abre `logs/stream` (SSE), mostra o `log.snapshot`
 * e vai anexando as linhas `log` até o evento `end`. Para tentativas já terminadas o servidor
 * devolve snapshot + end de imediato, então o mesmo caminho mostra o log final.
 * O componente deve ser montado com `key` = run:tarefa:tentativa para zerar o estado.
 */
export function LogViewer({ runId, task, attempt, onSelectAttempt, live = false }: Props) {
  const [lines, setLines] = useState<string[]>([]);
  const [endState, setEndState] = useState<string | null>(null);
  const [autoScroll, setAutoScroll] = useState(true);
  const bodyRef = useRef<HTMLDivElement>(null);

  const path = attempt > 0 ? logStreamPath(runId, task.task_id, attempt) : null;

  const onEvent = useCallback((event: SseEvent) => {
    if (event.event === "log.snapshot") {
      setLines(splitLines(event.data));
    } else if (event.event === "log") {
      let line = event.data;
      try {
        const payload = JSON.parse(event.data) as { line?: unknown; ts?: unknown };
        if (typeof payload.line === "string") {
          // mesma forma do log.txt (e do snapshot): hora no começo de cada linha
          line = typeof payload.ts === "string" ? `${payload.ts} ${payload.line}` : payload.line;
        }
      } catch {
        // linha crua
      }
      const clean = line.replace(/\r?\n$/, "");
      setLines((prev) => [...prev, clean]);
    } else if (event.event === "end") {
      setEndState(event.data || "end");
    }
  }, []);

  const sse = useSse(path, onEvent);

  useEffect(() => {
    if (!autoScroll || !bodyRef.current) return;
    bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [lines, autoScroll]);

  function handleScroll() {
    const el = bodyRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 12;
    if (atBottom !== autoScroll) setAutoScroll(atBottom);
  }

  const attemptInfo = task.attempts.find((a) => a.number === attempt) ?? null;
  const finished =
    endState != null || sse.status === "closed" || (attemptInfo != null && isTerminal(attemptInfo.state));
  const finalState = endState && endState !== "end" ? endState : (attemptInfo?.state ?? task.state);

  return (
    <div className="log-viewer" data-testid="log-viewer">
      <div className="log-header">
        <div className="log-title">
          <strong>{t("logs.title", { task: task.task_id })}</strong>
          {task.attempts.length > 1 && onSelectAttempt ? (
            <div
              className="attempt-chips"
              role="group"
              aria-label={t("logs.attemptSelect")}
              data-testid="attempt-chips"
            >
              {task.attempts.map((a) => {
                const selected = a.number === attempt;
                return (
                  <button
                    key={a.number}
                    type="button"
                    className={`attempt-chip state-${a.state.toLowerCase()}${selected ? " selected" : ""}`}
                    aria-pressed={selected}
                    onClick={() => onSelectAttempt(a.number)}
                    title={a.error ?? undefined}
                    data-testid={`attempt-chip-${a.number}`}
                    data-state={a.state}
                  >
                    <span className="attempt-chip-label">{attemptChipLabel(a)}</span>
                    <span className="attempt-chip-duration">{attemptDurationText(a, live)}</span>
                  </button>
                );
              })}
            </div>
          ) : (
            attempt > 0 && (
              <span className="muted">
                {t("logs.attempt", { number: attempt })}
                {attemptInfo && <> · {attemptDurationText(attemptInfo, live)}</>}
              </span>
            )
          )}
        </div>
        <div className="log-status">
          {task.state === "RETRY_WAIT" && (
            <span className="badge state-retry_wait" data-testid="log-retry-wait">
              {t("logs.retryWait", { next: task.attempts.length + 1, max: task.max_attempts })}
            </span>
          )}
          {sse.status === "error" && sse.error ? (
            <span className="error-inline" role="alert">
              {t("logs.error", { message: sse.error })}
            </span>
          ) : finished ? (
            <span className="muted" data-testid="log-finished">
              {t("logs.finished", { state: stateLabel(finalState) })}
              {attemptInfo?.exit_code != null && <> · {t("logs.exitCode", { code: attemptInfo.exit_code })}</>}
            </span>
          ) : path ? (
            <span className="streaming" data-testid="log-streaming">
              <span className="pulse" aria-hidden="true" />
              {t("logs.streaming")}
            </span>
          ) : null}
          <label className="autoscroll">
            <input type="checkbox" checked={autoScroll} onChange={(e) => setAutoScroll(e.target.checked)} />
            {t("logs.autoscroll")}
          </label>
        </div>
      </div>
      <div className="log-body" ref={bodyRef} onScroll={handleScroll} data-testid="log-body" tabIndex={0}>
        {!path ? (
          <div className="log-placeholder">{t("logs.waiting")}</div>
        ) : lines.length === 0 ? (
          <div className="log-placeholder">{sse.status === "connecting" ? t("common.loading") : t("logs.empty")}</div>
        ) : (
          lines.map((line, index) => (
            <div className="log-line" key={index}>
              <span className="log-no" aria-hidden="true">
                {index + 1}
              </span>
              <span className="log-text">{line}</span>
            </div>
          ))
        )}
      </div>
      <div className="log-footer muted">{t("logs.lines", { count: lines.length })}</div>
    </div>
  );
}
