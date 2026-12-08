import { clearToken, getToken } from "../auth/token";
import { t } from "../i18n";
import type {
  ActionTypeOut,
  AlertChannelOut,
  AlertDeliveryOut,
  AlertRuleIn,
  AlertRuleOut,
  ApiErrorBody,
  CancelOut,
  DoctorOut,
  MaintenanceOut,
  MetricsOut,
  OverviewOut,
  Page,
  PipelineIR,
  PipelineOut,
  PipelinePatch,
  RegisterFileResult,
  RegisterResult,
  RunCreate,
  RunOut,
  ScheduleCreate,
  ScheduleOut,
  SchedulePatch,
  SchedulePreview,
  ServerInfo,
  SystemAction,
  SystemActionOut,
  SystemOut,
  TaskSourceOut,
  TriggerIn,
  TriggerOut,
  ValidateResult,
  VersionDiffOut,
  VersionOut,
} from "./types";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown[];

  constructor(status: number, code: string, message: string, details: unknown[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return t("error.unauthorized");
    return t("error.status", { status: error.status, message: error.message });
  }
  if (error instanceof TypeError) return t("error.network");
  if (error instanceof Error) return t("error.generic", { message: error.message });
  return t("error.generic", { message: String(error) });
}

/**
 * Mensagem para mostrar junto de um campo: erros de validação (422) e conflitos (409) já vêm
 * do servidor em pt-BR e são mostrados como estão; o resto passa por describeError.
 */
export function validationMessage(error: unknown): string {
  if (error instanceof ApiError && (error.status === 422 || error.status === 409) && error.message) {
    return error.message;
  }
  return describeError(error);
}

export function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

async function parseError(res: Response): Promise<ApiError> {
  let body: ApiErrorBody | null = null;
  try {
    body = (await res.json()) as ApiErrorBody;
  } catch {
    body = null;
  }
  const err = body?.error;
  return new ApiError(
    res.status,
    err?.code ?? `http_${res.status}`,
    err?.message ?? res.statusText ?? `HTTP ${res.status}`,
    err?.details ?? [],
  );
}

/** Trata 401 de qualquer chamada: limpa o token e volta à tela de conexão. */
export function handleUnauthorized(res: Response): void {
  if (res.status === 401) clearToken(true);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = authHeaders(init.headers);
  headers.set("Accept", "application/json, text/plain;q=0.9, */*;q=0.8");
  if (init.body != null && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  handleUnauthorized(res);
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  const contentType = res.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) return (await res.json()) as T;
  return (await res.text()) as unknown as T;
}

function query(params: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  info: () => request<ServerInfo>("/info"),

  listPipelines: () => request<PipelineOut[]>("/pipelines"),
  getPipeline: (ref: string) => request<PipelineOut>(`/pipelines/${encodeURIComponent(ref)}`),
  patchPipeline: (ref: string, body: PipelinePatch) =>
    request<PipelineOut>(`/pipelines/${encodeURIComponent(ref)}`, { method: "PATCH", body: JSON.stringify(body) }),
  listVersions: (ref: string) => request<VersionOut[]>(`/pipelines/${encodeURIComponent(ref)}/versions`),
  getVersion: (ref: string, number: number) =>
    request<PipelineIR>(`/pipelines/${encodeURIComponent(ref)}/versions/${number}`),
  /** Código de cada tarefa da versão (inline ou recortado do .py), para leitura (S3-10). */
  getVersionCode: (ref: string, number: number) =>
    request<{ tasks: TaskSourceOut[] }>(`/pipelines/${encodeURIComponent(ref)}/versions/${number}/code`),
  /** Blocos adicionados, removidos e alterados entre duas versões (S3-08). */
  diffVersions: (ref: string, from: number, to: number) =>
    request<VersionDiffOut>(`/pipelines/${encodeURIComponent(ref)}/diff${query({ from, to })}`),
  /** A IR em YAML (texto) ou JSON (objeto), como `pipeorc export`. */
  exportPipeline: (ref: string, format: "yaml" | "json", version?: number) =>
    request<string | PipelineIR>(`/pipelines/${encodeURIComponent(ref)}/export${query({ format, version })}`),

  createRun: (body: RunCreate) => request<RunOut>("/runs", { method: "POST", body: JSON.stringify(body) }),
  listRuns: (params: {
    pipeline?: string;
    state?: string;
    /** início do período (ISO; inclusivo) */
    since?: string;
    /** fim do período (ISO; exclusivo) */
    until?: string;
    limit?: number;
    after?: string | null;
  }) => request<Page<RunOut>>(`/runs${query(params)}`),
  getRun: (id: string) => request<RunOut>(`/runs/${encodeURIComponent(id)}`),
  cancelRun: (id: string) => request<CancelOut>(`/runs/${encodeURIComponent(id)}:cancel`, { method: "POST" }),

  listSchedules: (pipeline: string) => request<ScheduleOut[]>(`/schedules${query({ pipeline })}`),
  createSchedule: (body: ScheduleCreate) =>
    request<ScheduleOut>("/schedules", { method: "POST", body: JSON.stringify(body) }),
  updateSchedule: (id: string, body: SchedulePatch) =>
    request<ScheduleOut>(`/schedules/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(body) }),
  deletePipeline: (ref: string) => request<void>(`/pipelines/${encodeURIComponent(ref)}`, { method: "DELETE" }),
  deleteSchedule: (id: string) => request<void>(`/schedules/${encodeURIComponent(id)}`, { method: "DELETE" }),
  previewSchedule: (cron: string, timezone: string, signal?: AbortSignal) =>
    request<SchedulePreview>(`/schedules:preview${query({ cron, timezone })}`, signal ? { signal } : {}),
  /** Registra as pipelines de um .py (ou pasta) da máquina do servidor, como `pipeorc register`. */
  registerFile: (path: string) =>
    request<RegisterFileResult>("/pipelines:register-file", { method: "POST", body: JSON.stringify({ path }) }),
  /** Registra uma IR (o construtor salva por aqui, o mesmo endpoint das tags: S3-08). */
  registerIr: (ir: PipelineIR) =>
    request<RegisterResult>("/pipelines:register", { method: "POST", body: JSON.stringify(ir) }),
  /** Valida uma IR sem salvar (S3-07). */
  validateIr: (ir: PipelineIR, signal?: AbortSignal) =>
    request<ValidateResult>("/pipelines:validate", {
      method: "POST",
      body: JSON.stringify(ir),
      ...(signal ? { signal } : {}),
    }),

  system: () => request<SystemOut>("/system"),
  maintenance: () => request<MaintenanceOut | null>("/system/maintenance"),
  doctor: () => request<DoctorOut>("/system/doctor"),
  doctorClean: () => request<{ removed: number }>("/system/doctor:clean", { method: "POST" }),
  systemAction: (action: SystemAction) => request<SystemActionOut>(`/system:${action}`, { method: "POST" }),

  /** Tipos de ação do servidor (núcleo + plugins), para a paleta do construtor (DoR-8). */
  actionTypes: () => request<ActionTypeOut[]>("/action-types"),

  /** Métricas de todas as pipelines e as 10 últimas falhas (página Visão geral, DoR-15). */
  overview: (last = 50) => request<OverviewOut>(`/metrics${query({ last })}`),
  pipelineMetrics: (ref: string, last = 50) =>
    request<MetricsOut>(`/pipelines/${encodeURIComponent(ref)}/metrics${query({ last })}`),

  alertChannels: () => request<AlertChannelOut[]>("/alert-channels"),
  listAlerts: (ref: string) => request<AlertRuleOut[]>(`/pipelines/${encodeURIComponent(ref)}/alerts`),
  createAlert: (ref: string, body: AlertRuleIn) =>
    request<AlertRuleOut>(`/pipelines/${encodeURIComponent(ref)}/alerts`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteAlert: (ref: string, id: string) =>
    request<void>(`/pipelines/${encodeURIComponent(ref)}/alerts/${encodeURIComponent(id)}`, { method: "DELETE" }),
  testAlert: (id: string) => request<AlertDeliveryOut>(`/alerts/${encodeURIComponent(id)}:test`, { method: "POST" }),
  runAlerts: (runId: string) => request<AlertDeliveryOut[]>(`/runs/${encodeURIComponent(runId)}/alerts`),

  listTriggers: (ref: string) => request<TriggerOut[]>(`/pipelines/${encodeURIComponent(ref)}/triggers`),
  createTrigger: (ref: string, body: TriggerIn) =>
    request<TriggerOut>(`/pipelines/${encodeURIComponent(ref)}/triggers`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteTrigger: (ref: string, id: string) =>
    request<void>(`/pipelines/${encodeURIComponent(ref)}/triggers/${encodeURIComponent(id)}`, { method: "DELETE" }),

  getLogs: (runId: string, taskId: string, attempt: number, tail?: number) =>
    request<string>(
      `/runs/${encodeURIComponent(runId)}/tasks/${encodeURIComponent(taskId)}/attempts/${attempt}/logs${query({ tail })}`,
    ),
};

/** Fluxo global de eventos (`/events`), opcionalmente filtrado pelo id da pipeline. */
export function serverEventsPath(pipelineId?: string | null): string {
  return `/events${query({ pipeline: pipelineId ?? undefined })}`;
}

export function runEventsPath(runId: string): string {
  return `/runs/${encodeURIComponent(runId)}/events`;
}

export function logStreamPath(runId: string, taskId: string, attempt: number): string {
  return `/runs/${encodeURIComponent(runId)}/tasks/${encodeURIComponent(taskId)}/attempts/${attempt}/logs/stream`;
}

/** URL completa do webhook de entrada, montada no navegador com o token recém-criado (só na criação). */
export function hookUrl(pipeline: string, token: string): string {
  return `${window.location.origin}${API_BASE}/hooks/${encodeURIComponent(pipeline)}/${token}`;
}
