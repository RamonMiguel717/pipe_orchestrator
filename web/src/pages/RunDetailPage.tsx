import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, runEventsPath } from "../api/client";
import { queryKeys, useRun, useVersion } from "../api/queries";
import type { SseEvent } from "../api/sse";
import { isTerminal, type RunOut, type TaskRunOut } from "../api/types";
import { useSse } from "../api/useSse";
import { LogViewer } from "../components/LogViewer";
import { RunButton } from "../components/RunButton";
import { Card, EmptyState, ErrorBox, KeyValue, Loading, PageHeader, StateBadge, TypeBadge } from "../components/ui";
import { topologicalOrder } from "../graph/transform";
import { t, triggerLabel } from "../i18n";
import { formatDateTime, formatDuration, formatValue, shortId } from "../utils/format";
import { useNow } from "../utils/useNow";

function attemptDuration(task: TaskRunOut, live: boolean): string {
  const attempt = task.attempts[task.attempts.length - 1];
  if (!attempt) return "—";
  return formatDuration(attempt.started_at, attempt.finished_at, live && !isTerminal(attempt.state));
}

function pickDefaultTask(tasks: TaskRunOut[]): string | null {
  const running = tasks.find((task) => task.state === "RUNNING");
  if (running) return running.task_id;
  const failed = tasks.find((task) => task.state === "FAILED");
  if (failed) return failed.task_id;
  return tasks[0]?.task_id ?? null;
}

function orderTasks(tasks: TaskRunOut[], order: string[] | null): TaskRunOut[] {
  if (!order) return tasks;
  const index = new Map(order.map((id, i) => [id, i]));
  return [...tasks].sort((a, b) => (index.get(a.task_id) ?? 1e9) - (index.get(b.task_id) ?? 1e9));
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
            {t("run.title")} <code className="run-id" title={run.id}>{shortId(run.id)}</code>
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
        actions={<RunButton pipeline={run.pipeline_name} label={t("run.rerun")} />}
      />
      <div className="meta-strip">
        <KeyValue
          items={[
            {
              label: t("run.pipeline"),
              value: <Link to={`/pipelines/${encodeURIComponent(run.pipeline_name)}`}>{run.pipeline_name}</Link>,
            },
            { label: t("run.version"), value: t("pipelines.version", { number: run.version }) },
            { label: t("run.trigger"), value: triggerLabel(run.trigger) },
            { label: t("run.created"), value: formatDateTime(run.created_at) },
            { label: t("run.started"), value: formatDateTime(run.started_at) },
            { label: t("run.finished"), value: formatDateTime(run.finished_at) },
            { label: t("run.duration"), value: formatDuration(run.started_at ?? run.created_at, run.finished_at, live) },
          ]}
        />
      </div>
      {run.error && (
        <div className="alert alert-error" role="alert" data-testid="run-error">
          <strong>{t("run.error")}</strong>
          <pre className="alert-pre">{run.error}</pre>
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

  // Seleção inicial só depois de conhecer a ordem topológica (ou de desistir dela), para cair no primeiro passo real.
  const orderSettled = order != null || ir.isError || !ir.isFetching;
  useEffect(() => {
    if (selectedTaskId == null && tasks.length > 0 && orderSettled) setSelectedTaskId(pickDefaultTask(tasks));
  }, [tasks, selectedTaskId, orderSettled]);

  // Atualizações ao vivo: cada evento do run dispara uma releitura (fonte única = GET /runs/{id}).
  const onEvent = useCallback(
    (event: SseEvent) => {
      if (event.event === "run.state" || event.event === "task.state" || event.event === "attempt.state" || event.event === "end") {
        void queryClient.invalidateQueries({ queryKey: queryKeys.run(id) });
      }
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
  const attempt =
    selectedTask == null
      ? 0
      : selectedAttempt != null && selectedTask.attempts.some((a) => a.number === selectedAttempt)
        ? selectedAttempt
        : selectedTask.current_attempt > 0
          ? selectedTask.current_attempt
          : (selectedTask.attempts[selectedTask.attempts.length - 1]?.number ?? 0);
  const params = Object.entries(run.params ?? {});

  return (
    <>
      <RunHeader run={run} live={live} />
      {sse.status === "error" && sse.error && (
        <div className="alert alert-warn" role="status">
          {sse.error}
        </div>
      )}

      <div className="grid-run">
        <Card title={t("run.tasks.title")} actions={<span className="muted">{t("run.tasks.hint")}</span>} className="card-tasks">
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
                  return (
                    <tr
                      key={task.task_id}
                      className={selected ? "row-selected" : undefined}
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
                      </td>
                      <td>
                        <TypeBadge type={task.type} />
                      </td>
                      <td>
                        <StateBadge state={task.state} testId={`task-state-${task.task_id}`} />
                      </td>
                      <td>
                        {task.current_attempt > 0 ? (
                          t("run.tasks.attempt", { current: task.current_attempt, max: task.max_attempts })
                        ) : (
                          <span className="muted">{t("run.tasks.noAttempt")}</span>
                        )}
                      </td>
                      <td>{attemptDuration(task, live)}</td>
                      <td className="cell-error" title={task.error ?? undefined}>
                        {task.error ? <span className="error-text">{task.error}</span> : <span className="muted">—</span>}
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

      {selectedTask ? (
        <LogViewer
          key={`${run.id}:${selectedTask.task_id}:${attempt}`}
          runId={run.id}
          task={selectedTask}
          attempt={attempt}
          onSelectAttempt={setSelectedAttempt}
        />
      ) : (
        <p className="muted">{t("logs.selectTask")}</p>
      )}
    </>
  );
}
