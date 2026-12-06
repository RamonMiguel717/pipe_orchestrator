import { t } from "../i18n";

/** Progresso do download de uma imagem Docker (evento `pull.progress`, S1-04). */
export interface PullProgress {
  image: string;
  status: "started" | "downloading" | "done" | "failed";
  percent: number | null;
  error?: string;
}

export type PullsByTask = Record<string, PullProgress>;

const STATUSES = new Set(["started", "downloading", "done", "failed"]);

/** Aplica o `data` de um evento `pull.progress`; dados inválidos deixam o estado como está. */
export function applyPullEvent(state: PullsByTask, raw: string): PullsByTask {
  let data: Record<string, unknown>;
  try {
    data = JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return state;
  }
  const taskId = data.task_id;
  const status = data.status;
  if (typeof taskId !== "string" || typeof status !== "string" || !STATUSES.has(status)) return state;
  const percent = typeof data.percent === "number" ? Math.max(0, Math.min(100, Math.round(data.percent))) : null;
  const previous = state[taskId];
  return {
    ...state,
    [taskId]: {
      image: typeof data.image === "string" ? data.image : (previous?.image ?? ""),
      status: status as PullProgress["status"],
      percent: percent ?? (status === "downloading" ? (previous?.percent ?? null) : null),
      error: typeof data.error === "string" ? data.error : undefined,
    },
  };
}

export function isPulling(progress: PullProgress | undefined): progress is PullProgress {
  return progress != null && (progress.status === "started" || progress.status === "downloading");
}

export function pullText(progress: PullProgress): string {
  if (progress.percent != null && progress.status === "downloading") {
    return t("run.pull.progress", { image: progress.image, percent: progress.percent });
  }
  return t("run.pull.started", { image: progress.image });
}
