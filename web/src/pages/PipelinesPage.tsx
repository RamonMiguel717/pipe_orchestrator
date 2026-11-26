import { Link } from "react-router-dom";
import { useLastRun, usePipelines } from "../api/queries";
import type { PipelineOut } from "../api/types";
import { RunButton } from "../components/RunButton";
import { EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";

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
      <td>{pipeline.schedule ? <code>{pipeline.schedule}</code> : <span className="muted">{t("pipelines.noSchedule")}</span>}</td>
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
  return (
    <>
      <PageHeader title={t("pipelines.title")} subtitle={t("pipelines.subtitle")} />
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
