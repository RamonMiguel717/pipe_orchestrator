import { useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ApiError, serverEventsPath } from "../api/client";
import {
  invalidatePipelineSummaries,
  queryKeys,
  usePipeline,
  useRecentRuns,
  useVersion,
  useVersions,
} from "../api/queries";
import type { PipelineOut } from "../api/types";
import { useLiveRefresh } from "../api/useLiveRefresh";
import { AlertsCard } from "../components/AlertsCard";
import { DeletePipelineButton } from "../components/DeletePipelineButton";
import { MaxParallelRunsEditor } from "../components/MaxParallelRunsEditor";
import { MetricsCard } from "../components/MetricsCard";
import { RunButton } from "../components/RunButton";
import { SchedulesCard } from "../components/SchedulesCard";
import { TriggersCard } from "../components/TriggersCard";
import { Card, EmptyState, ErrorBox, KeyValue, Loading, PageHeader, StateBadge } from "../components/ui";
import { t, triggerLabel } from "../i18n";
import { formatDateTime, formatDuration, formatValue, shortId } from "../utils/format";
import { describeFire, untilText } from "../utils/schedule";
import { useNow } from "../utils/useNow";

const LIVE_EVENTS = ["run.state", "schedule.fired", "schedule.missed", "schedule.skipped"] as const;

function NextFire({ pipeline }: { pipeline: PipelineOut }) {
  useNow(!!pipeline.next_fire_at, 30_000);
  if (!pipeline.next_fire_at) {
    return (
      <span className="muted" data-testid="pipeline-next-fire" title={t("pipelines.noNextFire")}>
        {t("common.empty")}
      </span>
    );
  }
  const now = new Date();
  return (
    <span data-testid="pipeline-next-fire">
      <time dateTime={pipeline.next_fire_at} title={formatDateTime(pipeline.next_fire_at)}>
        {describeFire(pipeline.next_fire_at, now)}
      </time>{" "}
      <span className="muted">({untilText(pipeline.next_fire_at, now)})</span>
    </span>
  );
}

// React Flow é pesado: carregado só nesta rota (ADR-0007, riscos).
const PipelineGraph = lazy(() => import("../graph/PipelineGraph"));

function OriginBadge({ kind }: { kind: string }) {
  const label = kind === "builder" ? t("pipeline.origin.builder") : t("pipeline.origin.tags");
  return (
    <span className={`chip origin origin-${kind}`} data-testid="origin-badge" title={t("pipeline.origin")}>
      {label}
    </span>
  );
}

export function PipelineDetailPage() {
  const { ref = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const pipeline = usePipeline(ref);
  const versions = useVersions(ref);

  const requested = Number(searchParams.get("v"));
  const latest = pipeline.data?.latest_version ?? null;
  const selectedVersion = requested > 0 ? requested : latest;
  const ir = useVersion(ref, selectedVersion);
  const recent = useRecentRuns(pipeline.data?.name ?? "", 5);

  // Disparos do agendador e runs desta pipeline atualizam a página sem recarregar (S2-01, S2-03).
  const queryClient = useQueryClient();
  const pipelineId = pipeline.data?.id ?? null;
  const pipelineName = pipeline.data?.name ?? "";
  useLiveRefresh(pipelineId ? serverEventsPath(pipelineId) : null, LIVE_EVENTS, (kinds) => {
    if (kinds.has("run.state")) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.recentRuns(pipelineName) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.lastRun(pipelineName) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.pipelineMetrics(ref) });
    }
    if ([...kinds].some((kind) => kind.startsWith("schedule.")) && pipelineId) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.schedules(pipelineId) });
      invalidatePipelineSummaries(queryClient, [ref, pipelineId, pipelineName]);
    }
  });

  if (pipeline.isPending) return <Loading />;
  if (pipeline.isError) {
    if (pipeline.error instanceof ApiError && pipeline.error.status === 404) {
      return (
        <EmptyState title={t("pipeline.notFound")}>
          <Link to="/pipelines" className="btn btn-ghost">
            {t("common.goHome")}
          </Link>
        </EmptyState>
      );
    }
    return <ErrorBox error={pipeline.error} onRetry={() => void pipeline.refetch()} />;
  }

  const p = pipeline.data;
  const params = Object.entries(p.params ?? {});

  return (
    <>
      <PageHeader
        eyebrow={
          <Link to="/pipelines" className="muted">
            ← {t("nav.pipelines")}
          </Link>
        }
        title={
          <span className="title-with-badge">
            {p.name}
            <OriginBadge kind={p.source_kind} />
          </span>
        }
        subtitle={p.description || t("pipelines.noDescription")}
        actions={
          <>
            <RunButton pipeline={p.name} />
            {p.latest_version != null && (
              <Link to={`/builder/${encodeURIComponent(p.name)}`} className="btn" data-testid="pipeline-open-builder">
                {p.source_kind === "builder" ? t("pipeline.openBuilder") : t("pipeline.viewBlocks")}
              </Link>
            )}
            <DeletePipelineButton name={p.name} pipelineRef={ref} />
          </>
        }
      />

      <div className="meta-strip">
        <KeyValue
          items={[
            {
              label: t("pipeline.latestVersion"),
              value:
                p.latest_version != null ? t("pipelines.version", { number: p.latest_version }) : t("common.empty"),
            },
            { label: t("pipeline.nextFire"), value: <NextFire pipeline={p} /> },
            {
              label: t("pipeline.schedulesEnabled"),
              value: (
                <span data-testid="pipeline-schedules-enabled">
                  {p.schedules_enabled > 0 ? p.schedules_enabled : t("common.none")}
                </span>
              ),
            },
            { label: t("pipeline.origin"), value: <OriginBadge kind={p.source_kind} /> },
            { label: t("pipeline.maxParallel"), value: <MaxParallelRunsEditor pipeline={p} pipelineRef={ref} /> },
          ]}
        />
      </div>

      <Card
        title={selectedVersion != null ? t("pipeline.graph.title", { number: selectedVersion }) : t("pipeline.title")}
        actions={
          ir.data ? <span className="muted">{t("pipeline.graph.tasks", { count: ir.data.tasks.length })}</span> : null
        }
        className="card-graph"
      >
        {selectedVersion == null ? (
          <EmptyState title={t("pipeline.graph.empty")} />
        ) : ir.isPending ? (
          <Loading />
        ) : ir.isError ? (
          <ErrorBox error={ir.error} onRetry={() => void ir.refetch()} />
        ) : (
          <Suspense fallback={<Loading />}>
            <PipelineGraph ir={ir.data} />
          </Suspense>
        )}
      </Card>

      <MetricsCard pipeline={ref} />

      <SchedulesCard pipeline={p} pipelineRef={ref} />

      <div className="grid-2">
        <AlertsCard pipelineRef={ref} />
        <TriggersCard pipeline={p.name} pipelineRef={ref} />
      </div>

      <div className="grid-2">
        <Card title={t("pipeline.params.title")}>
          {params.length === 0 ? (
            <p className="muted">{t("pipeline.params.empty")}</p>
          ) : (
            <table className="table table-compact" data-testid="params-table">
              <thead>
                <tr>
                  <th>{t("pipeline.params.name")}</th>
                  <th>{t("pipeline.params.default")}</th>
                </tr>
              </thead>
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

        <Card title={t("pipeline.versions.title")}>
          {versions.isPending ? (
            <Loading />
          ) : versions.isError ? (
            <ErrorBox error={versions.error} />
          ) : (
            <table className="table table-compact" data-testid="versions-table">
              <thead>
                <tr>
                  <th>{t("pipeline.versions.col.number")}</th>
                  <th>{t("pipeline.versions.col.tasks")}</th>
                  <th>{t("pipeline.versions.col.created")}</th>
                  <th>{t("pipeline.versions.col.hash")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {[...versions.data]
                  .sort((a, b) => b.number - a.number)
                  .map((v) => (
                    <tr key={v.number} className={v.number === selectedVersion ? "row-selected" : undefined}>
                      <td>
                        {t("pipelines.version", { number: v.number })}{" "}
                        {v.number === latest && (
                          <span className="chip chip-soft">{t("pipeline.versions.current")}</span>
                        )}
                      </td>
                      <td>{v.task_count}</td>
                      <td>{formatDateTime(v.created_at)}</td>
                      <td>
                        <code title={v.ir_hash}>{shortId(v.ir_hash, 12)}</code>
                      </td>
                      <td className="cell-actions">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => setSearchParams(v.number === latest ? {} : { v: String(v.number) })}
                          disabled={v.number === selectedVersion}
                        >
                          {t("pipeline.versions.view")}
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <Card
        title={t("pipeline.runs.title")}
        actions={
          <Link to={`/runs?pipeline=${encodeURIComponent(p.name)}`} className="btn btn-ghost btn-sm">
            {t("pipeline.runs.all")}
          </Link>
        }
      >
        {recent.isPending ? (
          <Loading />
        ) : recent.isError ? (
          <ErrorBox error={recent.error} />
        ) : recent.data.items.length === 0 ? (
          <p className="muted">{t("pipeline.runs.empty")}</p>
        ) : (
          <table className="table table-compact">
            <thead>
              <tr>
                <th>{t("runs.col.run")}</th>
                <th>{t("runs.col.state")}</th>
                <th>{t("runs.col.trigger")}</th>
                <th>{t("runs.col.created")}</th>
                <th>{t("runs.col.duration")}</th>
              </tr>
            </thead>
            <tbody>
              {recent.data.items.map((run) => (
                <tr key={run.id}>
                  <td>
                    <Link to={`/runs/${encodeURIComponent(run.id)}`}>
                      <code>{shortId(run.id)}</code>
                    </Link>
                  </td>
                  <td>
                    <StateBadge state={run.state} />
                  </td>
                  <td>{triggerLabel(run.trigger)}</td>
                  <td>{formatDateTime(run.created_at)}</td>
                  <td>{formatDuration(run.started_at, run.finished_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
