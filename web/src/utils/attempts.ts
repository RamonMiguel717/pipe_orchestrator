/** Tentativas de um passo (S2-06, S2-16): rótulos, durações e qual log mostrar. */
import { isTerminal, type AttemptOut, type TaskRunOut } from "../api/types";
import { stateLabel, t } from "../i18n";
import { formatDuration } from "./format";

/** "1 · Falhou", "2 · Sucesso"… */
export function attemptChipLabel(attempt: Pick<AttemptOut, "number" | "state">): string {
  return t("logs.attemptChip", { number: attempt.number, state: stateLabel(attempt.state) });
}

/** Duração de uma tentativa; enquanto ela roda (e `live`), conta até agora. */
export function attemptDurationText(
  attempt: Pick<AttemptOut, "state" | "started_at" | "finished_at">,
  live: boolean,
): string {
  return formatDuration(attempt.started_at, attempt.finished_at, live && !isTerminal(attempt.state));
}

/**
 * Duração do passo inteiro: do início da primeira tentativa ao fim da última, incluindo as esperas
 * entre tentativas. Enquanto o passo não termina (e `live`), conta até agora.
 */
export function taskDurationText(task: Pick<TaskRunOut, "state" | "attempts">, live: boolean): string {
  const first = task.attempts[0];
  const last = task.attempts[task.attempts.length - 1];
  if (!first || !last) return "—";
  const running = live && !isTerminal(task.state);
  return formatDuration(first.started_at, running ? null : last.finished_at, running);
}

export function latestAttemptNumber(task: Pick<TaskRunOut, "current_attempt" | "attempts">): number {
  const last = task.attempts[task.attempts.length - 1]?.number ?? 0;
  return Math.max(task.current_attempt, last);
}

/** Tentativa cujo log mostrar: a escolhida, se existir; senão a mais recente (0 = nenhuma ainda). */
export function resolveAttempt(
  task: Pick<TaskRunOut, "current_attempt" | "attempts"> | null,
  selected: number | null,
): number {
  if (!task) return 0;
  if (selected != null && task.attempts.some((a) => a.number === selected)) return selected;
  return latestAttemptNumber(task);
}

/** Passo aberto por padrão no detalhe do run: o que roda, o que espera nova tentativa, o que falhou, ou o primeiro. */
export function pickDefaultTask(tasks: Pick<TaskRunOut, "task_id" | "state">[]): string | null {
  for (const state of ["RUNNING", "WAITING", "RETRY_WAIT", "FAILED"]) {
    const found = tasks.find((task) => task.state === state);
    if (found) return found.task_id;
  }
  return tasks[0]?.task_id ?? null;
}
