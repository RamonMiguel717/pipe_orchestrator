import { Link, useSearchParams } from "react-router-dom";
import { usePipelines, useRunsInfinite } from "../api/queries";
import { RUN_STATES, isTerminal } from "../api/types";
import { EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { stateLabel, t, triggerLabel } from "../i18n";
import { useNow } from "../utils/useNow";
import { formatDateTime, formatDuration, shortId } from "../utils/format";

export function RunsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const pipeline = searchParams.get("pipeline") ?? "";
  const state = searchParams.get("state") ?? "";
  const pipelines = usePipelines();
  const runs = useRunsInfinite({ pipeline: pipeline || undefined, state: state || undefined });
  const items = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const anyLive = items.some((run) => !isTerminal(run.state));
  useNow(anyLive);

  function update(key: "pipeline" | "state", value: string) {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next, { replace: true });
  }

  return (
    <>
      <PageHeader title={t("runs.title")} subtitle={t("runs.subtitle")} />

      <div className="filters" data-testid="runs-filters">
        <label className="field field-inline">
          <span>{t("runs.filter.pipeline")}</span>
          <select value={pipeline} onChange={(e) => update("pipeline", e.target.value)} data-testid="filter-pipeline">
            <option value="">{t("runs.filter.all")}</option>
            {(pipelines.data ?? []).map((p) => (
              <option key={p.id} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field field-inline">
          <span>{t("runs.filter.state")}</span>
          <select value={state} onChange={(e) => update("state", e.target.value)} data-testid="filter-state">
            <option value="">{t("runs.filter.allStates")}</option>
            {RUN_STATES.map((s) => (
              <option key={s} value={s}>
                {stateLabel(s)}
              </option>
            ))}
          </select>
        </label>
      </div>

      {runs.isPending ? (
        <Loading />
      ) : runs.isError ? (
        <ErrorBox error={runs.error} onRetry={() => void runs.refetch()} />
      ) : items.length === 0 ? (
        <EmptyState title={t("runs.empty")} />
      ) : (
        <>
          <div className="card table-wrap">
            <table className="table" data-testid="runs-table">
              <thead>
                <tr>
                  <th>{t("runs.col.run")}</th>
                  <th>{t("runs.col.pipeline")}</th>
                  <th>{t("runs.col.version")}</th>
                  <th>{t("runs.col.state")}</th>
                  <th>{t("runs.col.trigger")}</th>
                  <th>{t("runs.col.created")}</th>
                  <th>{t("runs.col.duration")}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((run) => (
                  <tr key={run.id} data-testid={`run-row-${run.id}`} data-state={run.state}>
                    <td>
                      <Link to={`/runs/${encodeURIComponent(run.id)}`} className="row-title">
                        <code>{shortId(run.id)}</code>
                      </Link>
                    </td>
                    <td>
                      <Link to={`/pipelines/${encodeURIComponent(run.pipeline_name)}`}>{run.pipeline_name}</Link>
                    </td>
                    <td>
                      <span className="chip chip-soft">{t("pipelines.version", { number: run.version })}</span>
                    </td>
                    <td>
                      <StateBadge state={run.state} />
                    </td>
                    <td>{triggerLabel(run.trigger)}</td>
                    <td>{formatDateTime(run.created_at)}</td>
                    <td>{formatDuration(run.started_at ?? run.created_at, run.finished_at, !isTerminal(run.state))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="load-more">
            {runs.hasNextPage ? (
              <button
                type="button"
                className="btn"
                onClick={() => void runs.fetchNextPage()}
                disabled={runs.isFetchingNextPage}
                data-testid="load-more"
              >
                {runs.isFetchingNextPage ? t("runs.loadingMore") : t("action.loadMore")}
              </button>
            ) : (
              <span className="muted">{t("runs.end")}</span>
            )}
          </div>
        </>
      )}
    </>
  );
}
