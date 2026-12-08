import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, runEventsPath } from "../api/client";
import { queryKeys, useRun, useRunAlerts, useVersion } from "../api/queries";
import type { SseEvent } from "../api/sse";
import { isCancellable, isTerminal, type RunOut, type TaskRunOut } from "../api/types";
import { useSse } from "../api/useSse";
import { CancelRunButton } from "../components/CancelRunButton";
import { LogViewer } from "../components/LogViewer";
import { RunButton } from "../components/RunButton";
import { Card, EmptyState, ErrorBox, KeyValue, Loading, PageHeader, StateBadge, TypeBadge } from "../components/ui";
import { topologicalOrder } from "../graph/transform";
import { t, triggerLabel } from "../i18n";
import { latestAttemptNumber, pickDefaultTask, resolveAttempt, taskDurationText } from "../utils/attempts";
import { countdownText, formatDateTime, formatDuration, formatValue, shortId } from "../utils/format";
import { applyPullEvent, isPulling, type PullsByTask, pullText } from "../utils/pull";
import { useNow } from "../utils/useNow";

function orderTasks(tasks: TaskRunOut[], order: string[] | null): TaskRunOut[] {
  if (!order) return tasks;
  const index = new Map(order.map((id, i) => [id, i]));
  return [...tasks].sort((a, b) => (index.get(a.task_id) ?? 1e9) - (index.get(b.task_id) ?? 1e9));
}

/** Próxima verificação (WAITING) ou tentativa (RETRY_WAIT), com contagem regressiva (S4-09, D-10). */
function NextMoment({ task }: { task: TaskRunOut }) {
  const at = task.state === "WAITING" ? task.next_check_at : task.state === "RETRY_WAIT" ? task.next_attempt_at : null;
  if (!at) return null;
  const key = task.state === "WAITING" ? "run.tasks.nextCheck" : "run.tasks.nextAttempt";
  return (
    <div className="next-moment muted" data-testid={`task-next-${task.task_id}`} title={formatDateTime(at)}>
      {t(key, { when: countdownText(at) })}
    </div>
  );
}

/** Verificações já feitas pelo passo wait na tentativa atual. */
function waitChecks(task: TaskRunOut): number {
  const last = task.attempts[task.attempts.length - 1];
  return last?.checks ?? 0;
}

/** Alertas enviados por este run (S4-03): canal, destino e se chegou. */
function RunAlerts({ run }: { run: RunOut }) {
  const alerts = useRunAlerts(run.id, run.state === "FAILED");
  if (run.state !== "FAILED" || !alerts.data || alerts.data.length === 0) return null;
  return (
    <Card title={t("alerts.run.title")} className="card-run-alerts">
      <ul className="plain-list" data-testid="run-alerts">
        {alerts.data.map((d) => (
          <li key={d.id} className={d.status === "sent" ? "alert-test ok" : "alert-test bad"}>
            <strong>{d.channel}</strong> → <code className="break">{d.target}</code> ·{" "}
            {d.status === "sent" ? t("alerts.run.sent") : t("alerts.run.failed", { error: d.error ?? "" })}{" "}
            <span className="muted">{formatDateTime(d.created_at)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function RunHeader({ run, live }: { run: RunOut; live: boolean }) {
  return (
    <>
      <PageHeader
        eyebrow={
          <Link to="/runs" className="muted">
            ← {t("nav.runs")}
          </Link>
        }
        title={
          <span className="title-with-badge">
            {t("run.title")}{" "}
            <code className="run-id" title={run.id}>
              {shortId(run.id)}
            </code>
            <StateBadge state={run.state} testId="run-state" />
            {live && (
              <span className="chip live" title={t("run.liveHint")} data-testid="run-live">
                <span className="pulse" aria-hidden="true" />
                {t("run.live")}
              </span>
            )}
          </span>
        }
        subtitle={live ? t("run.liveHint") : t("run.finishedHint")}
        actions={
          <>
            {isCancellable(run.state) && <CancelRunButton run={run} />}
            <RunButton pipeline={run.pipeline_name} label={t("run.rerun")} />
          </>
        }
      />
      <div className="meta-strip">
        <KeyValue
          items={[
            {
              label: t("run.pipeline"),
              value: <Link to={`/pipelines/${encodeURIComponent(run.pipeline_name)}`}>{run.pipeline_name}</Link>,
            },
            { label: t("run.version"), value: t("pipelines.version", { number: run.version }) },
            {
              label: t("run.trigger"),
              value: run.parent_run_id ? (
                <span data-testid="run-parent">
                  {t("run.triggeredBy")}{" "}
                  <Link to={`/runs/${encodeURIComponent(run.parent_run_id)}`}>
                    <code>{shortId(run.parent_run_id)}</code>
                  </Link>
                </span>
              ) : (
                triggerLabel(run.trigger)
              ),
            },
            { label: t("run.created"), value: formatDateTime(run.created_at) },
            { label: t("run.started"), value: formatDateTime(run.started_at) },
            { label: t("run.finished"), value: formatDateTime(run.finished_at) },
            { label: t("run.duration"), value: formatDuration(run.started_at, run.finished_at, live) },
          ]}
        />
      </div>
      {run.error && (
        <div
          className={`alert ${run.state === "CANCELLED" ? "alert-warn" : "alert-error"}`}
          role="alert"
          data-testid="run-error"
        >
          <div>
            <strong>{run.state === "CANCELLED" ? t("run.cancelReason") : t("run.error")}</strong>
            <pre className="alert-pre">{run.error}</pre>
          </div>
        </div>
      )}
    </>
  );
}

export function RunDetailPage() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();
  const runQuery = useRun(id);
  const run = runQuery.data;
  const live = run ? !isTerminal(run.state) : false;
  useNow(live);

  const ir = useVersion(run?.pipeline_name ?? "", run?.version ?? null);
  const order = useMemo(() => (ir.data ? topologicalOrder(ir.data) : null), [ir.data]);
  const tasks = useMemo(() => orderTasks(run?.tasks ?? [], order), [run?.tasks, order]);

  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [selectedAttempt, setSelectedAttempt] = useState<number | null>(null);
  const [pulls, setPulls] = useState<PullsByTask>({});

  // Seleção inicial só depois de conhecer a ordem topológica (ou de desistir dela), para cair no primeiro passo real.
  const orderSettled = order != null || ir.isError || !ir.isFetching;
  useEffect(() => {
    if (selectedTaskId == null && tasks.length > 0 && orderSettled) setSelectedTaskId(pickDefaultTask(tasks));
  }, [tasks, selectedTaskId, orderSettled]);

  // Atualizações ao vivo: cada evento do run dispara uma releitura (fonte única = GET /runs/{id}).
  const onEvent = useCallback(
    (event: SseEvent) => {
      if (
        event.event === "run.state" ||
        event.event === "task.state" ||
        event.event === "attempt.state" ||
        event.event === "end"
      ) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.run(id) });
      }
      if (event.event === "pull.progress") setPulls((state) => applyPullEvent(state, event.data));
    },
    [queryClient, id],
  );
  const sse = useSse(live && id ? runEventsPath(id) : null, onEvent);

  if (runQuery.isPending) return <Loading />;
  if (runQuery.isError) {
    if (runQuery.error instanceof ApiError && runQuery.error.status === 404) {
      return (
        <EmptyState title={t("run.notFound")}>
          <Link to="/runs" className="btn btn-ghost">
            {t("nav.runs")}
          </Link>
        </EmptyState>
      );
    }
    return <ErrorBox error={runQuery.error} onRetry={() => void runQuery.refetch()} />;
  }
  if (!run) return null;

  const selectedTask = tasks.find((task) => task.task_id === selectedTaskId) ?? null;
  const attempt = resolveAttempt(selectedTask, selectedAttempt);
  const params = Object.entries(run.params ?? {});

  // Escolher a tentativa mais recente volta ao modo "seguir a última" (uma nova tentativa abre sozinha).
  function selectAttempt(number: number) {
    setSelectedAttempt(selectedTask && number === latestAttemptNumber(selectedTask) ? null : number);
  }

  return (
    <>
      <RunHeader run={run} live={live} />
      {sse.status === "error" && sse.error && (
        <div className="alert alert-warn" role="status">
          {sse.error}
        </div>
      )}

      <div className="grid-run">
        <Card
          title={t("run.tasks.title")}
          actions={<span className="muted">{t("run.tasks.hint")}</span>}
          className="card-tasks"
        >
          {tasks.length === 0 ? (
            <p className="muted">{t("run.tasks.empty")}</p>
          ) : (
            <table className="table table-compact table-clickable" data-testid="tasks-table">
              <thead>
                <tr>
                  <th>{t("run.tasks.col.task")}</th>
                  <th>{t("run.tasks.col.type")}</th>
                  <th>{t("run.tasks.col.state")}</th>
                  <th>{t("run.tasks.col.attempt")}</th>
                  <th>{t("run.tasks.col.duration")}</th>
                  <th>{t("run.tasks.col.error")}</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((task) => {
                  const selected = task.task_id === selectedTaskId;
                  const pull = pulls[task.task_id];
                  const classes = [
                    selected ? "row-selected" : "",
                    task.branch_skipped ? "row-branch-skipped" : "",
                  ].filter(Boolean);
                  return (
                    <tr
                      key={task.task_id}
                      className={classes.length ? classes.join(" ") : undefined}
                      title={task.branch_skipped ? t("run.tasks.branchSkipped") : undefined}
                      data-branch-skipped={task.branch_skipped ? "true" : undefined}
                      aria-selected={selected}
                      tabIndex={0}
                      role="button"
                      data-testid={`task-row-${task.task_id}`}
                      data-state={task.state}
                      onClick={() => {
                        setSelectedTaskId(task.task_id);
                        setSelectedAttempt(null);
                      }}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          setSelectedTaskId(task.task_id);
                          setSelectedAttempt(null);
                        }
                      }}
                    >
                      <td>
                        <span className="row-title">{task.task_id}</span>
                        {live && isPulling(pull) && (
                          <div className="pull-progress" data-testid={`pull-${task.task_id}`} role="status">
                            <span>{pullText(pull)}</span>
                            <progress max={100} value={pull.percent ?? undefined} />
                          </div>
                        )}
                      </td>
                      <td>
                        <TypeBadge type={task.type} />
                      </td>
                      <td>
                        <StateBadge state={task.state} testId={`task-state-${task.task_id}`} />
                        {task.branch_skipped && (
                          <div className="muted next-moment">{t("run.tasks.branchSkippedShort")}</div>
                        )}
                        {live && <NextMoment task={task} />}
                      </td>
                      <td data-testid={`task-attempt-${task.task_id}`}>
                        {task.current_attempt > 0 ? (
                          <>
                            {t("run.tasks.attempt", { current: task.current_attempt, max: task.max_attempts })}
                            {task.type === "wait" && waitChecks(task) > 0 && (
                              <div className="muted next-moment">
                                {t("run.tasks.checks", { count: waitChecks(task) })}
                              </div>
                            )}
                          </>
                        ) : (
                          <span className="muted">
                            {isTerminal(task.state) ? t("run.tasks.notStarted") : t("run.tasks.noAttempt")}
                          </span>
                        )}
                      </td>
                      <td data-testid={`task-duration-${task.task_id}`}>{taskDurationText(task, live)}</td>
                      <td className="cell-error" title={task.error ?? undefined}>
                        {task.error ? (
                          <span className="error-text">{task.error}</span>
                        ) : (
                          <span className="muted">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={t("run.params")} className="card-params">
          {params.length === 0 ? (
            <p className="muted">{t("run.params.empty")}</p>
          ) : (
            <table className="table table-compact">
              <tbody>
                {params.map(([name, value]) => (
                  <tr key={name}>
                    <td>
                      <code>{name}</code>
                    </td>
                    <td>
                      <code>{formatValue(value)}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <RunAlerts run={run} />

      {selectedTask ? (
        <LogViewer
          key={`${run.id}:${selectedTask.task_id}:${attempt}`}
          runId={run.id}
          task={selectedTask}
          attempt={attempt}
          onSelectAttempt={selectAttempt}
          live={live}
        />
      ) : (
        <p className="muted">{t("logs.selectTask")}</p>
      )}
    </>
  );
}
