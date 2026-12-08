import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, serverEventsPath, validationMessage } from "../api/client";
import {
  queryKeys,
  useDoctor,
  useDoctorClean,
  useMaintenance,
  usePipelines,
  useRegisterFile,
  useSystem,
  useSystemAction,
} from "../api/queries";
import {
  isTerminal,
  type DoctorRow,
  type MaintenanceOut,
  type RegisterFileResult,
  type RegisterResult,
  type SystemAction,
  type SystemOut,
} from "../api/types";
import { useLiveRefresh } from "../api/useLiveRefresh";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { RunButton } from "../components/RunButton";
import { Card, ErrorBox, KeyValue, Loading, PageHeader, StateBadge } from "../components/ui";
import { hasKey, t, triggerLabel, type MessageKey } from "../i18n";
import { formatDateTime, formatDuration, formatDurationMs, shortId } from "../utils/format";
import {
  cleanPath,
  fileName,
  isSlow,
  sourceFiles,
  waitOutcome,
  type Probe,
  type WaitOutcome,
} from "../utils/operations";
import { useNow } from "../utils/useNow";

const LAST_PATH_KEY = "pipeorc.ops.lastPath";
const LAST_PIPELINE_KEY = "pipeorc.ops.lastPipeline";
const RUN_EVENTS = ["run.state"] as const;

function remembered(key: string): string {
  try {
    return window.localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

function remember(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // armazenamento bloqueado: só deixa de lembrar
  }
}

/** Cartão com âncora (#registrar, #rodar…) para o menu do topo da página. */
function Section({
  id,
  title,
  actions,
  children,
}: {
  id: string;
  title: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div id={id} className="ops-section" data-testid={`ops-${id}`}>
      <Card title={title} actions={actions}>
        {children}
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ 1. registrar ou atualizar
function RegisteredLine({ result }: { result: RegisterResult }) {
  const name = result.pipeline.name;
  const number = result.version.number;
  const diff = result.diff;
  const schedule = result.schedule;
  return (
    <li className="ops-result-line" data-testid={`register-result-${name}`}>
      <span className={`badge ${result.created ? "state-success" : "state-skipped"}`}>
        {result.created ? t("ops.register.created") : t("ops.register.unchanged")}
      </span>
      <span className="ops-result-text">
        <Link to={`/pipelines/${encodeURIComponent(name)}`} className="row-title">
          {name}
        </Link>{" "}
        {result.created ? t("ops.register.createdText", { number }) : t("ops.register.unchangedText", { number })}
        {diff && diff.added.length + diff.removed.length + diff.changed.length > 0 && (
          <span className="muted">
            {" "}
            {t("ops.register.diff", {
              added: diff.added.length,
              removed: diff.removed.length,
              changed: diff.changed.length,
            })}
          </span>
        )}
        {schedule && (
          <span className="muted">
            {" "}
            {schedule.enabled
              ? t("ops.register.scheduleOn", { cron: schedule.cron, next: formatDateTime(schedule.next_fire_at) })
              : t("ops.register.scheduleOff", { cron: schedule.cron })}
          </span>
        )}
      </span>
      <RunButton pipeline={name} size="sm" />
    </li>
  );
}

function RegisterOutcome({ result }: { result: RegisterFileResult }) {
  return (
    <div className="ops-result" role="status" data-testid="register-result">
      {result.files.map((file) => (
        <div key={file.path}>
          <div className="ops-result-file">
            <code>{file.path}</code>
          </div>
          {file.pipelines.length === 0 ? (
            <p className="muted">{t("ops.register.noneInFile")}</p>
          ) : (
            <ul className="ops-result-list">
              {file.pipelines.map((item) => (
                <RegisteredLine key={item.pipeline.id} result={item} />
              ))}
            </ul>
          )}
          {file.warnings.length > 0 && (
            <div className="alert alert-warn" data-testid="register-warnings">
              <div>
                <strong>{t("ops.register.warnings")}</strong>
                <ul className="ops-plain-list">
                  {file.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function RegisterError({ error }: { error: unknown }) {
  // o servidor manda, em details, o que o Python disse ao importar o arquivo (erro de tag ou traceback)
  const details =
    error instanceof ApiError
      ? (error.details as Array<{ message?: string }>).map((d) => d?.message).filter((m): m is string => !!m)
      : [];
  return (
    <div className="alert alert-error ops-register-error" role="alert" data-testid="register-error">
      <div className="ops-grow">
        <strong>{validationMessage(error)}</strong>
        {details.map((detail) => (
          <pre className="alert-pre" key={detail}>
            {detail}
          </pre>
        ))}
      </div>
    </div>
  );
}

function RegisterSection() {
  const [path, setPath] = useState(() => remembered(LAST_PATH_KEY));
  const pipelines = usePipelines();
  const mutation = useRegisterFile();
  const known = sourceFiles(pipelines.data ?? []);
  const cleaned = cleanPath(path);

  function register(target: string) {
    const value = cleanPath(target);
    if (!value) return;
    setPath(value);
    remember(LAST_PATH_KEY, value);
    mutation.mutate(value);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    register(path);
  }

  return (
    <Section id="registrar" title={t("ops.register.title")}>
      <form onSubmit={submit} className="ops-form" data-testid="register-form">
        <label className="field ops-grow">
          <span>{t("ops.register.label")}</span>
          <input
            type="text"
            className="input-mono"
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder={t("ops.register.placeholder")}
            spellCheck={false}
            autoComplete="off"
            data-testid="register-path"
          />
          <span className="field-hint">{t("ops.register.hint")}</span>
        </label>
        <button
          type="submit"
          className="btn btn-primary"
          disabled={!cleaned || mutation.isPending}
          data-testid="register-submit"
        >
          {mutation.isPending ? t("ops.register.pending") : t("ops.register.submit")}
        </button>
      </form>

      {mutation.isError && <RegisterError error={mutation.error} />}
      {mutation.isSuccess && <RegisterOutcome result={mutation.data} />}

      {known.length > 0 && (
        <div className="ops-known" data-testid="register-known">
          <h3 className="ops-subtitle">{t("ops.register.known")}</h3>
          <ul className="ops-known-list">
            {known.map((file) => (
              <li key={file.path} className="ops-known-item">
                <div className="ops-grow">
                  <code className="ops-path" title={file.path}>
                    {file.path}
                  </code>
                  <div className="ops-chips">
                    {file.pipelines.map((name) => (
                      <Link key={name} to={`/pipelines/${encodeURIComponent(name)}`} className="chip chip-soft">
                        {name}
                      </Link>
                    ))}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => register(file.path)}
                  disabled={mutation.isPending}
                  title={t("ops.register.againTitle", { file: fileName(file.path) })}
                  data-testid={`register-again-${fileName(file.path)}`}
                >
                  {t("ops.register.again")}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ 2. rodar e acompanhar
function RunSection() {
  const pipelines = usePipelines();
  const [choice, setChoice] = useState(() => remembered(LAST_PIPELINE_KEY));
  const items = pipelines.data ?? [];
  const selected = items.find((p) => p.name === choice)?.name ?? items[0]?.name ?? "";

  return (
    <Section id="rodar" title={t("ops.run.title")}>
      {pipelines.isPending ? (
        <Loading />
      ) : pipelines.isError ? (
        <ErrorBox error={pipelines.error} onRetry={() => void pipelines.refetch()} />
      ) : items.length === 0 ? (
        <p className="muted">{t("ops.run.empty")}</p>
      ) : (
        <>
          <div className="ops-form">
            <label className="field ops-grow">
              <span>{t("ops.run.label")}</span>
              <select
                value={selected}
                onChange={(e) => {
                  setChoice(e.target.value);
                  remember(LAST_PIPELINE_KEY, e.target.value);
                }}
                data-testid="run-select"
              >
                {items.map((p) => (
                  <option key={p.id} value={p.name}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <span onClickCapture={() => remember(LAST_PIPELINE_KEY, selected)}>
              <RunButton pipeline={selected} label={t("ops.run.submit")} />
            </span>
          </div>
          <p className="field-hint">{t("ops.run.hint")}</p>
        </>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ 3. runs recentes
function RecentRunsSection() {
  const queryClient = useQueryClient();
  const runs = useQuery({ queryKey: [...queryKeys.runsRoot, "latest"], queryFn: () => api.listRuns({ limit: 6 }) });
  const items = runs.data?.items ?? [];
  useNow(items.some((run) => !isTerminal(run.state)));
  useLiveRefresh(serverEventsPath(), RUN_EVENTS, () => {
    void queryClient.invalidateQueries({ queryKey: [...queryKeys.runsRoot, "latest"] });
  });

  return (
    <Section
      id="runs"
      title={t("ops.runs.title")}
      actions={
        <Link to="/runs" className="btn btn-ghost btn-sm">
          {t("ops.runs.all")}
        </Link>
      }
    >
      {runs.isPending ? (
        <Loading />
      ) : runs.isError ? (
        <ErrorBox error={runs.error} onRetry={() => void runs.refetch()} />
      ) : items.length === 0 ? (
        <p className="muted">{t("runs.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table table-compact" data-testid="ops-runs-table">
            <thead>
              <tr>
                <th>{t("runs.col.run")}</th>
                <th>{t("runs.col.pipeline")}</th>
                <th>{t("runs.col.state")}</th>
                <th>{t("runs.col.trigger")}</th>
                <th>{t("runs.col.created")}</th>
                <th>{t("runs.col.duration")}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((run) => (
                <tr key={run.id}>
                  <td>
                    <Link to={`/runs/${encodeURIComponent(run.id)}`} className="row-title">
                      <code>{shortId(run.id)}</code>
                    </Link>
                  </td>
                  <td>{run.pipeline_name}</td>
                  <td>
                    <StateBadge state={run.state} />
                  </td>
                  <td>{triggerLabel(run.trigger)}</td>
                  <td>{formatDateTime(run.created_at)}</td>
                  <td>{formatDuration(run.started_at, run.finished_at, !isTerminal(run.state))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ 4. diagnóstico
const DOCTOR_BADGE: Record<string, string> = { ok: "state-success", warn: "state-retry_wait", error: "state-failed" };

function doctorName(row: DoctorRow): string {
  const key = `ops.doctor.name.${row.name}`;
  return hasKey(key) ? t(key) : row.name;
}

function doctorStatus(status: string): string {
  const key = `ops.doctor.status.${status}`;
  return hasKey(key) ? t(key) : status;
}

function DoctorSection() {
  const doctor = useDoctor();
  const clean = useDoctorClean();
  const [confirming, setConfirming] = useState(false);
  const orphans = doctor.data?.orphans ?? 0;

  return (
    <Section
      id="diagnostico"
      title={t("ops.doctor.title")}
      actions={
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => {
            clean.reset();
            void doctor.refetch();
          }}
          disabled={doctor.isFetching}
          data-testid="doctor-run"
        >
          {doctor.isFetching ? t("ops.doctor.running") : doctor.data ? t("ops.doctor.again") : t("ops.doctor.run")}
        </button>
      }
    >
      {doctor.isError && !doctor.isFetching ? (
        <ErrorBox error={doctor.error} onRetry={() => void doctor.refetch()} />
      ) : !doctor.data ? (
        doctor.isFetching ? (
          <Loading label={t("ops.doctor.runningHint")} />
        ) : (
          <p className="muted">{t("ops.doctor.intro")}</p>
        )
      ) : (
        <>
          <div className="table-wrap">
            <table className="table table-compact" data-testid="doctor-table">
              <thead>
                <tr>
                  <th>{t("ops.doctor.col.check")}</th>
                  <th>{t("ops.doctor.col.status")}</th>
                  <th>{t("ops.doctor.col.detail")}</th>
                </tr>
              </thead>
              <tbody>
                {doctor.data.rows.map((row) => (
                  <tr key={row.name} data-testid={`doctor-row-${row.name}`} data-status={row.status}>
                    <td className="ops-nowrap">{doctorName(row)}</td>
                    <td>
                      <span className={`badge ${DOCTOR_BADGE[row.status] ?? ""}`}>{doctorStatus(row.status)}</span>
                    </td>
                    <td>{row.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {orphans > 0 && (
            <div className="ops-actions">
              <button
                type="button"
                className="btn btn-danger-outline"
                onClick={() => setConfirming(true)}
                disabled={clean.isPending}
                data-testid="doctor-clean"
              >
                {t("ops.doctor.clean", { count: orphans })}
              </button>
            </div>
          )}
          {clean.isSuccess && (
            <p className="muted" role="status" data-testid="doctor-cleaned">
              {t("ops.doctor.cleaned", { count: clean.data.removed })}
            </p>
          )}
          {clean.isError && (
            <p className="error-inline" role="alert">
              {validationMessage(clean.error)}
            </p>
          )}
        </>
      )}
      {confirming && (
        <ConfirmDialog
          title={t("ops.doctor.cleanTitle", { count: orphans })}
          confirmLabel={t("ops.doctor.cleanConfirm")}
          danger
          onDismiss={() => setConfirming(false)}
          onConfirm={() => {
            setConfirming(false);
            clean.mutate();
          }}
          testId="doctor-clean-dialog"
        >
          <p>{t("ops.doctor.cleanBody")}</p>
        </ConfirmDialog>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ 5. servidor: reiniciar, atualizar, parar
function actionLabel(action: string): string {
  const key = `ops.server.action.${action}`;
  return hasKey(key) ? t(key) : action;
}

function LastMaintenance({ last }: { last: MaintenanceOut }) {
  const state = last.state === "done" || last.state === "running" ? last.state : "failed";
  const badge = { done: "state-success", running: "state-running", failed: "state-failed" }[state];
  const stateKey = `ops.server.state.${state}` as const;
  return (
    <div className="ops-last" data-testid="maintenance-last" data-state={state}>
      <h3 className="ops-subtitle">{t("ops.server.last")}</h3>
      <p className="ops-last-line">
        <span className={`badge ${badge}`}>{t(stateKey)}</span>
        <strong>{actionLabel(last.action)}</strong>
        <span className="muted">{formatDateTime(last.finished_at ?? last.started_at)}</span>
      </p>
      {last.message && <p>{last.message}</p>}
      {last.notes.map((note) => (
        <p key={note} className="muted">
          {note}
        </p>
      ))}
      {last.log && (
        <details className="ops-log">
          <summary>{t("ops.server.log")}</summary>
          <pre data-testid="maintenance-log">{last.log}</pre>
        </details>
      )}
    </div>
  );
}

function ConfirmAction({
  action,
  system,
  busy,
  onConfirm,
  onDismiss,
}: {
  action: SystemAction;
  system: SystemOut;
  busy: boolean;
  onConfirm: () => void;
  onDismiss: () => void;
}) {
  // chaves montadas: uma por ação (parar, reiniciar, atualizar), todas no catálogo
  const title = `ops.server.confirm.${action}.title` as const;
  const ok = `ops.server.confirm.${action}.ok` as const;
  const body = `ops.server.confirm.${action}.body` as const;
  return (
    <ConfirmDialog
      title={t(title)}
      confirmLabel={t(ok)}
      danger={action === "stop"}
      busy={busy}
      onConfirm={onConfirm}
      onDismiss={onDismiss}
      testId={`server-${action}-dialog`}
    >
      <p>{t(body, { repo: system.update.repo ?? "" })}</p>
      {action === "update" && !system.update.ui && <p>{t("ops.server.confirm.update.noUi")}</p>}
      {system.active_runs > 0 && (
        <p className="error-text" data-testid="server-active-warning">
          {t("ops.server.confirm.active", { count: system.active_runs })}
        </p>
      )}
      {system.pending_runs > 0 && action !== "stop" && (
        <p>{t("ops.server.confirm.pending", { count: system.pending_runs })}</p>
      )}
    </ConfirmDialog>
  );
}

export interface Waiting {
  action: SystemAction;
  bootId: string;
  since: number;
  dataDir: string;
}

function ServerSection({ onStarted }: { onStarted: (waiting: Waiting) => void }) {
  const system = useSystem();
  const last = useMaintenance();
  const mutation = useSystemAction();
  const [confirming, setConfirming] = useState<SystemAction | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (system.isPending) {
    return (
      <Section id="servidor" title={t("ops.server.title")}>
        <Loading />
      </Section>
    );
  }
  if (system.isError) {
    return (
      <Section id="servidor" title={t("ops.server.title")}>
        <ErrorBox error={system.error} onRetry={() => void system.refetch()} />
      </Section>
    );
  }
  const info = system.data;
  const locked = !info.controllable || mutation.isPending;

  function start(action: SystemAction) {
    setError(null);
    mutation.mutate(action, {
      onSuccess: (out) => {
        setConfirming(null);
        onStarted({ action, bootId: out.boot_id, since: Date.now(), dataDir: info.data_dir });
      },
      onError: (err) => {
        setConfirming(null);
        setError(validationMessage(err));
      },
    });
  }

  return (
    <Section id="servidor" title={t("ops.server.title")}>
      <div className="ops-kv">
        <KeyValue
          items={[
            { label: t("ops.server.url"), value: <code>{info.url}</code> },
            { label: t("ops.server.version"), value: info.version },
            { label: t("ops.server.since"), value: formatDateTime(info.started_at) },
            { label: t("ops.server.pid"), value: info.pid },
            {
              label: t("ops.server.runs"),
              value: t("ops.server.runsValue", { active: info.active_runs, pending: info.pending_runs }),
            },
            { label: t("ops.server.dataDir"), value: <code>{info.data_dir}</code> },
            { label: t("ops.server.python"), value: <code>{info.local_python}</code> },
          ]}
        />
      </div>

      {!info.controllable && (
        <div className="alert alert-warn" data-testid="server-not-controllable">
          {t("ops.server.notControllable")}
        </div>
      )}
      {error && (
        <div className="alert alert-error" role="alert" data-testid="server-error">
          {error}
        </div>
      )}

      <ul className="ops-server-actions">
        <li>
          <button
            type="button"
            className="btn"
            onClick={() => setConfirming("restart")}
            disabled={locked}
            data-testid="server-restart"
          >
            {t("ops.server.action.restart")}
          </button>
          <span className="field-hint">{t("ops.server.hint.restart")}</span>
        </li>
        <li>
          <button
            type="button"
            className="btn"
            onClick={() => setConfirming("update")}
            disabled={locked || !info.update.available}
            data-testid="server-update"
          >
            {t("ops.server.action.update")}
          </button>
          <span className="field-hint">{info.update.available ? t("ops.server.hint.update") : info.update.reason}</span>
        </li>
        <li>
          <button
            type="button"
            className="btn btn-danger-outline"
            onClick={() => setConfirming("stop")}
            disabled={locked}
            data-testid="server-stop"
          >
            {t("ops.server.action.stop")}
          </button>
          <span className="field-hint">{t("ops.server.hint.stop")}</span>
        </li>
      </ul>

      {last.data && <LastMaintenance last={last.data} />}

      {confirming && (
        <ConfirmAction
          action={confirming}
          system={info}
          busy={mutation.isPending}
          onConfirm={() => start(confirming)}
          onDismiss={() => setConfirming(null)}
        />
      )}
    </Section>
  );
}

/** Tela de espera enquanto o servidor para, reinicia ou é atualizado: sonda até ele responder de novo. */
function WaitPanel({ waiting, onBack }: { waiting: Waiting; onBack: () => void }) {
  const [outcome, setOutcome] = useState<WaitOutcome>("waiting");
  const [elapsed, setElapsed] = useState(0);
  const back = useRef(onBack);
  back.current = onBack;
  const titleKey = `ops.wait.${waiting.action}.title` as const;
  const bodyKey = `ops.wait.${waiting.action}.body` as const;

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    async function probe() {
      let result: Probe;
      try {
        result = { ok: true, bootId: (await api.system()).boot_id };
      } catch {
        result = { ok: false };
      }
      if (cancelled) return;
      const next = waitOutcome(waiting.action, waiting.bootId, result);
      setOutcome(next);
      if (next === "back") {
        back.current();
        return;
      }
      timer = setTimeout(probe, next === "stopped" ? 4000 : 1500);
    }
    timer = setTimeout(probe, 1200);
    const clock = setInterval(() => setElapsed(Date.now() - waiting.since), 1000);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      clearInterval(clock);
    };
  }, [waiting]);

  if (outcome === "stopped") {
    return (
      <div className="card ops-wait" role="status" data-testid="server-stopped">
        <h2 className="ops-wait-title">{t("ops.wait.stopped.title")}</h2>
        <p>{t("ops.wait.stopped.body")}</p>
        <ul className="ops-plain-list">
          <li>{t("ops.wait.stopped.menu")}</li>
          <li>
            {t("ops.wait.stopped.cli")} <code>pipeorc server start --detach</code>
          </li>
        </ul>
        <p className="muted">{t("ops.wait.stopped.auto")}</p>
      </div>
    );
  }
  return (
    <div
      className="card ops-wait"
      role="status"
      aria-live="polite"
      data-testid="server-waiting"
      data-action={waiting.action}
    >
      <div className="loading">
        <span className="spinner" aria-hidden="true" />
        <h2 className="ops-wait-title">{t(titleKey)}</h2>
      </div>
      <p>{t(bodyKey)}</p>
      <p className="muted">{t("ops.wait.elapsed", { time: formatDurationMs(Math.max(elapsed, 1000)) })}</p>
      {isSlow(waiting.action, elapsed) && (
        <div className="alert alert-warn" data-testid="server-slow">
          {t("ops.wait.slow", { dir: waiting.dataDir })}
        </div>
      )}
    </div>
  );
}

const MENU: Array<{ id: string; label: MessageKey }> = [
  { id: "registrar", label: "ops.menu.register" },
  { id: "rodar", label: "ops.menu.run" },
  { id: "runs", label: "ops.menu.runs" },
  { id: "diagnostico", label: "ops.menu.doctor" },
  { id: "servidor", label: "ops.menu.server" },
];

export function SystemPage() {
  const queryClient = useQueryClient();
  const [waiting, setWaiting] = useState<Waiting | null>(null);

  // quem chega por um link com âncora (ex.: /system#registrar) cai na seção certa
  useEffect(() => {
    const id = window.location.hash.replace(/^#/, "");
    if (id) document.getElementById(id)?.scrollIntoView();
  }, []);

  if (waiting) {
    return (
      <>
        <PageHeader title={t("ops.title")} />
        <WaitPanel
          waiting={waiting}
          onBack={() => {
            // a atualização troca os arquivos da interface: recarrega para usar os novos
            if (waiting.action === "update") {
              window.location.reload();
              return;
            }
            setWaiting(null);
            void queryClient.invalidateQueries();
          }}
        />
      </>
    );
  }

  return (
    <>
      <PageHeader title={t("ops.title")} subtitle={t("ops.subtitle")} />
      <nav className="ops-menu" aria-label={t("ops.menu")} data-testid="ops-menu">
        {MENU.map((item, index) => (
          <a key={item.id} href={`#${item.id}`} className="ops-menu-item">
            <span className="ops-menu-number" aria-hidden="true">
              {index + 1}
            </span>
            {t(item.label)}
          </a>
        ))}
      </nav>
      <RegisterSection />
      <RunSection />
      <RecentRunsSection />
      <DoctorSection />
      <ServerSection onStarted={setWaiting} />
    </>
  );
}
