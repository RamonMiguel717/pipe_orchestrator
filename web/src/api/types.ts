/** Tipos espelhando pipeorc/server/api/schemas.py e pipeorc/ir/models.py. */

export type RunState = "PENDING" | "RUNNING" | "SUCCESS" | "FAILED" | "CANCELLED";
export type TaskState =
  | "PENDING"
  | "QUEUED"
  | "RUNNING"
  | "RETRY_WAIT"
  | "SUCCESS"
  | "FAILED"
  | "SKIPPED"
  | "CANCELLED";

export const RUN_STATES: RunState[] = ["PENDING", "RUNNING", "SUCCESS", "FAILED", "CANCELLED"];
/** Estados em que um run ainda pode ser cancelado (S2-08). */
export const CANCELLABLE_STATES: ReadonlySet<string> = new Set(["PENDING", "RUNNING"]);

export function isCancellable(state: string | undefined | null): boolean {
  return state != null && CANCELLABLE_STATES.has(state);
}
export const TERMINAL_STATES: ReadonlySet<string> = new Set(["SUCCESS", "FAILED", "SKIPPED", "CANCELLED"]);

export function isTerminal(state: string | undefined | null): boolean {
  return state != null && TERMINAL_STATES.has(state);
}

export type ActionType =
  | "step"
  | "test"
  | "extract"
  | "transform"
  | "load"
  | "notify"
  | "container"
  | "branch"
  | "wait";

export interface PipelineOut {
  id: string;
  name: string;
  description: string;
  source_kind: "tags" | "builder" | string;
  created_at: string | null;
  updated_at: string | null;
  latest_version: number | null;
  schedule: string | null;
  params: Record<string, unknown>;
  /** Runs desta pipeline que podem rodar ao mesmo tempo (os demais esperam na fila). */
  max_parallel_runs: number;
  /** Quantos agendamentos habilitados a pipeline tem. */
  schedules_enabled: number;
  /** Próximo disparo entre os agendamentos habilitados (ISO UTC) ou null. */
  next_fire_at: string | null;
  /** Arquivo .py de onde a versão atual foi registrada (null no construtor de blocos). */
  source_path?: string | null;
}

export interface VersionDiff {
  added: string[];
  removed: string[];
  changed: string[];
}

export interface RegisterResult {
  pipeline: PipelineOut;
  version: VersionOut;
  /** false = o arquivo não mudou; a pipeline continua na mesma versão. */
  created: boolean;
  diff: VersionDiff | null;
  schedule: ScheduleOut | null;
}

export interface PortOut {
  name: string;
  has_default: boolean;
}

/** Resposta de `POST /pipelines:validate` (S3-07). */
export interface ValidateResult {
  valid: boolean;
  message: string;
  blocks: Array<{ task_id: string; ports: PortOut[] }>;
  current_version: number | null;
  /** Salvar criaria uma versão nova? */
  would_change: boolean;
  diff: VersionDiff | null;
}

export interface VersionDiffOut {
  from_version: number;
  to_version: number;
  diff: VersionDiff;
}

export interface TaskSourceOut {
  task_id: string;
  source: string | null;
  path: string | null;
  /** Linha do arquivo onde a função começa. */
  line: number | null;
  error: string | null;
}

/** Item de `details` nos erros de validação (`ir_invalid`). */
export interface ValidationDetail {
  field?: string;
  message: string;
  task?: string;
  line?: number;
}

export interface RegisteredFile {
  path: string;
  warnings: string[];
  pipelines: RegisterResult[];
}

export interface RegisterFileResult {
  files: RegisteredFile[];
}

export type SystemAction = "stop" | "restart" | "update";

export interface MaintenanceOut {
  action: SystemAction | string;
  state: "running" | "done" | "failed" | string;
  step: string;
  message: string;
  notes: string[];
  started_at: string | null;
  finished_at: string | null;
  /** Fim do registro da operação; só vem em /system/maintenance. */
  log?: string | null;
}

export interface SystemOut {
  version: string;
  /** Muda a cada partida do servidor: é como a interface sabe que ele reiniciou. */
  boot_id: string;
  pid: number;
  started_at: string;
  url: string;
  data_dir: string;
  python: string;
  local_python: string;
  active_runs: number;
  pending_runs: number;
  controllable: boolean;
  ui_built: boolean;
  update: { available: boolean; reason: string; repo: string | null; ui: boolean };
  maintenance: MaintenanceOut | null;
}

export interface SystemActionOut {
  action: SystemAction;
  boot_id: string;
}

export interface DoctorRow {
  name: string;
  status: "ok" | "warn" | "error" | string;
  message: string;
  data?: Record<string, unknown>;
}

export interface DoctorOut {
  rows: DoctorRow[];
  orphans: number;
}

export interface PipelinePatch {
  max_parallel_runs?: number;
}

export type MissedPolicy = "skip" | "run_once" | "run_all";
export type OverlapPolicy = "skip" | "queue";
export type ScheduleSource = "definition" | "manual";

export const MISSED_POLICIES: MissedPolicy[] = ["skip", "run_once", "run_all"];
export const OVERLAP_POLICIES: OverlapPolicy[] = ["skip", "queue"];

export interface ScheduleOut {
  id: string;
  pipeline_id: string;
  pipeline_name: string;
  cron: string;
  timezone: string;
  enabled: boolean;
  /** "definition" = veio do schedule= de @pipeline no código; "manual" = criado pela API/CLI/interface. */
  source: ScheduleSource | string;
  missed_policy: MissedPolicy | string;
  overlap_policy: OverlapPolicy | string;
  max_catchup: number;
  next_fire_at: string | null;
  last_fire_at: string | null;
  last_skipped_at: string | null;
  skipped_count: number;
  /** Próximos disparos (ISO UTC); vazio quando desabilitado. */
  upcoming: string[];
  created_at: string | null;
  updated_at: string | null;
}

export interface ScheduleCreate {
  pipeline: string;
  cron: string;
  timezone?: string;
  enabled?: boolean;
  missed_policy?: MissedPolicy;
  overlap_policy?: OverlapPolicy;
  max_catchup?: number;
}

export interface SchedulePatch {
  cron?: string;
  timezone?: string;
  enabled?: boolean;
  missed_policy?: MissedPolicy;
  overlap_policy?: OverlapPolicy;
  max_catchup?: number;
}

export interface SchedulePreview {
  cron: string;
  timezone: string;
  upcoming: string[];
}

export interface CancelOut {
  run_id: string;
  result: "cancelled" | "requested";
  state: RunState | string;
}

export interface VersionOut {
  number: number;
  ir_hash: string;
  created_at: string | null;
  task_count: number;
}

export interface LocalExecutor {
  kind: "local";
}
export interface DockerExecutor {
  kind: "docker";
  image: string;
  env?: Record<string, string>;
}
export type ExecutorSpec = LocalExecutor | DockerExecutor;

export interface IRTask {
  id: string;
  type: ActionType;
  inputs: Record<string, string>;
  after: string[];
  retries: number;
  timeout_s: number | null;
  params: Record<string, unknown>;
  executor: ExecutorSpec;
  code?: unknown;
}

export interface PipelineIR {
  ir_version: string;
  pipeline: {
    name: string;
    description: string;
    version?: string | null;
    schedule: { cron: string } | null;
    params: Record<string, unknown>;
    source: { kind: "tags" | "builder" | string; module?: string | null; path?: string | null };
  };
  tasks: IRTask[];
}

export interface AttemptOut {
  number: number;
  state: TaskState;
  executor: string;
  started_at: string | null;
  finished_at: string | null;
  exit_code: number | null;
  error: string | null;
  has_outputs: boolean;
}

export interface TaskRunOut {
  task_id: string;
  type: ActionType | string;
  state: TaskState;
  current_attempt: number;
  max_attempts: number;
  error: string | null;
  attempts: AttemptOut[];
}

export interface RunOut {
  id: string;
  pipeline_id: string;
  pipeline_name: string;
  version: number;
  state: RunState;
  trigger: string;
  params: Record<string, unknown>;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
  tasks?: TaskRunOut[] | null;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface ExecutorInfo {
  kind: string;
  status: "ready" | "not_running" | "not_installed" | "unknown" | "error" | string;
  message: string;
  data?: Record<string, unknown>;
}

export interface ServerInfo {
  name: string;
  version: string;
  data_dir: string;
  executors: ExecutorInfo[];
  plugins: string[];
  ir_version: string;
}

export interface RunCreate {
  pipeline: string;
  version?: number;
  params?: Record<string, unknown>;
  trigger?: "manual" | "api";
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown[] };
}
