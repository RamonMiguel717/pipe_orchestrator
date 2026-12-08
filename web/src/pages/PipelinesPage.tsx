import { useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { serverEventsPath } from "../api/client";
import { invalidatePipelineSummaries, queryKeys, useLastRun, usePipelines } from "../api/queries";
import type { PipelineOut } from "../api/types";
import { useLiveRefresh } from "../api/useLiveRefresh";
import { RunButton } from "../components/RunButton";
import { EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";
import { describeFire } from "../utils/schedule";
import { useNow } from "../utils/useNow";

const LIVE_EVENTS = ["run.state", "schedule.fired", "schedule.missed", "schedule.skipped"] as const;

function LastRunCell({ pipeline }: { pipeline: string }) {
  const last = useLastRun(pipeline);
  if (last.isPending) return <span className="muted">{t("common.loading")}</span>;
  if (last.isError || !last.data) return <span className="muted">{t("pipelines.noRuns")}</span>;
  const run = last.data;
  return (
    <Link to={`/runs/${encodeURIComponent(run.id)}`} className="last-run" data-testid={`last-run-${pipeline}`}>
      <StateBadge state={run.state} />
      <span className="muted">{formatDateTime(run.created_at)}</span>
    </Link>
  );
}

/** Próximo disparo (ou "—") e, abaixo, o cron do código ou quantos agendamentos estão ativos. */
function ScheduleCell({ pipeline }: { pipeline: PipelineOut }) {
  const enabled = pipeline.schedules_enabled ?? 0;
  const next = pipeline.next_fire_at;
  let detail;
  if (enabled > 1) {
    detail = t("pipelines.schedules.many", { count: enabled });
  } else if (pipeline.schedule) {
    detail = <code>{pipeline.schedule}</code>; // cron do schedule= no código
  } else if (enabled === 1) {
    detail = t("pipelines.schedules.one");
  } else {
    detail = t("pipelines.noSchedule");
  }
  return (
    <div className="schedule-cell" data-testid={`pipeline-schedule-${pipeline.name}`}>
      <span className="schedule-cell-next" data-testid={`pipeline-next-fire-${pipeline.name}`}>
        {next ? (
          <time dateTime={next} title={t("pipelines.nextFireTitle", { when: formatDateTime(next) })}>
            {describeFire(next)}
          </time>
        ) : (
          <span className="muted" title={t("pipelines.noNextFire")}>
            {t("common.empty")}
          </span>
        )}
      </span>
      <span className="schedule-cell-detail muted">{detail}</span>
    </div>
  );
}

function PipelineRow({ pipeline }: { pipeline: PipelineOut }) {
  return (
    <tr data-testid={`pipeline-row-${pipeline.name}`}>
      <td>
        <Link to={`/pipelines/${encodeURIComponent(pipeline.name)}`} className="row-title">
          {pipeline.name}
        </Link>
      </td>
      <td className="cell-description">
        {pipeline.description || <span className="muted">{t("pipelines.noDescription")}</span>}
      </td>
      <td>
        {pipeline.latest_version != null ? (
          <span className="chip">{t("pipelines.version", { number: pipeline.latest_version })}</span>
        ) : (
          <span className="muted">{t("common.empty")}</span>
        )}
      </td>
      <td>
        <ScheduleCell pipeline={pipeline} />
      </td>
      <td>
        <LastRunCell pipeline={pipeline.name} />
      </td>
      <td className="cell-actions">
        <RunButton pipeline={pipeline.name} size="sm" />
      </td>
    </tr>
  );
}

export function PipelinesPage() {
  const pipelines = usePipelines();
  const queryClient = useQueryClient();
  useNow(true, 30_000); // "hoje às…" / "amanhã às…" acompanham o relógio
  // disparos do agendador e runs novos atualizam "próximo disparo" e "último run" sem recarregar
  useLiveRefresh(serverEventsPath(), LIVE_EVENTS, (kinds) => {
    if (kinds.has("run.state")) void queryClient.invalidateQueries({ queryKey: [...queryKeys.runsRoot, "last"] });
    if ([...kinds].some((kind) => kind.startsWith("schedule."))) invalidatePipelineSummaries(queryClient);
  });
  return (
    <>
      <PageHeader
        title={t("pipelines.title")}
        subtitle={t("pipelines.subtitle")}
        actions={
          <>
            <Link to="/builder/new" className="btn btn-primary" data-testid="pipelines-new">
              {t("pipelines.new")}
            </Link>
            <Link to="/system#registrar" className="btn" data-testid="pipelines-register">
              {t("pipelines.register")}
            </Link>
          </>
        }
      />
      {pipelines.isPending ? (
        <Loading />
      ) : pipelines.isError ? (
        <ErrorBox error={pipelines.error} onRetry={() => void pipelines.refetch()} />
      ) : pipelines.data.length === 0 ? (
        <EmptyState title={t("pipelines.empty")} hint={t("pipelines.emptyHint")} />
      ) : (
        <div className="card table-wrap">
          <table className="table" data-testid="pipelines-table">
            <thead>
              <tr>
                <th>{t("pipelines.col.name")}</th>
                <th>{t("pipelines.col.description")}</th>
                <th>{t("pipelines.col.version")}</th>
                <th>{t("pipelines.col.schedule")}</th>
                <th>{t("pipelines.col.lastRun")}</th>
                <th className="cell-actions">{t("pipelines.col.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {pipelines.data.map((pipeline) => (
                <PipelineRow key={pipeline.id} pipeline={pipeline} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
