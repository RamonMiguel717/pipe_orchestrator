import { useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { serverEventsPath } from "../api/client";
import { queryKeys, useOverview } from "../api/queries";
import type { FailedRunOut, MetricsOut } from "../api/types";
import { useLiveRefresh } from "../api/useLiveRefresh";
import { formatSeconds, RateCell } from "../components/MetricsCard";
import { Card, EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { t } from "../i18n";
import { formatDateTime, shortId } from "../utils/format";

const LIVE_EVENTS = ["run.state"] as const;

function MetricsRow({ m }: { m: MetricsOut }) {
  return (
    <tr data-testid={`overview-row-${m.pipeline}`}>
      <td>
        <Link to={`/pipelines/${encodeURIComponent(m.pipeline)}`} className="row-title">
          {m.pipeline}
        </Link>
      </td>
      <td className="num">
        {m.last === 0 ? <span className="muted">{t("common.empty")}</span> : <RateCell metrics={m} />}
      </td>
      <td className="num">{formatSeconds(m.p50_s)}</td>
      <td className="num">{formatSeconds(m.p95_s)}</td>
      <td className="num" data-testid={`overview-queued-${m.pipeline}`}>
        {m.queued}
        {m.running > 0 && <span className="muted"> {t("overview.running", { count: m.running })}</span>}
      </td>
      <td>
        {m.last_run_id && m.last_run_state ? (
          <Link to={`/runs/${encodeURIComponent(m.last_run_id)}`} className="last-run">
            <StateBadge state={m.last_run_state} />
            <span className="muted">{formatDateTime(m.last_run_at)}</span>
          </Link>
        ) : (
          <span className="muted">{t("pipelines.noRuns")}</span>
        )}
      </td>
    </tr>
  );
}

function FailureItem({ run }: { run: FailedRunOut }) {
  return (
    <li className="failure-item" data-testid={`overview-failure-${run.id}`}>
      <Link to={`/runs/${encodeURIComponent(run.id)}`} className="failure-link">
        <StateBadge state="FAILED" />
        <span className="row-title">{run.pipeline}</span>
        <code className="muted">{shortId(run.id)}</code>
        <span className="muted">{formatDateTime(run.finished_at)}</span>
      </Link>
      {run.error && <div className="failure-error muted">{run.error}</div>}
    </li>
  );
}

export function OverviewPage() {
  const overview = useOverview();
  const queryClient = useQueryClient();
  useLiveRefresh(serverEventsPath(), LIVE_EVENTS, () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.metricsRoot });
  });
  return (
    <>
      <PageHeader title={t("overview.title")} subtitle={t("overview.subtitle")} />
      {overview.isPending ? (
        <Loading />
      ) : overview.isError ? (
        <ErrorBox error={overview.error} onRetry={() => void overview.refetch()} />
      ) : overview.data.pipelines.length === 0 ? (
        <EmptyState title={t("pipelines.empty")} hint={t("pipelines.emptyHint")} />
      ) : (
        <div className="overview">
          <div className="card table-wrap">
            <table className="table" data-testid="overview-table">
              <thead>
                <tr>
                  <th>{t("pipelines.col.name")}</th>
                  <th className="num" title={t("metrics.rateHelp")}>
                    {t("metrics.col.rate")}
                  </th>
                  <th className="num">{t("metrics.col.p50")}</th>
                  <th className="num">{t("metrics.col.p95")}</th>
                  <th className="num">{t("metrics.col.queued")}</th>
                  <th>{t("pipelines.col.lastRun")}</th>
                </tr>
              </thead>
              <tbody>
                {overview.data.pipelines.map((m) => (
                  <MetricsRow key={m.pipeline_id} m={m} />
                ))}
              </tbody>
            </table>
            <p className="muted table-note">{t("overview.basis")}</p>
          </div>
          <Card title={t("overview.failures")}>
            {overview.data.recent_failures.length === 0 ? (
              <p className="muted" data-testid="overview-no-failures">
                {t("overview.noFailures")}
              </p>
            ) : (
              <ul className="failure-list" data-testid="overview-failures">
                {overview.data.recent_failures.map((run) => (
                  <FailureItem key={run.id} run={run} />
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
