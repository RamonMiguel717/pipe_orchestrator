import { useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { serverEventsPath } from "../api/client";
import { queryKeys, usePipelines, useRunsInfinite } from "../api/queries";
import { useLiveRefresh } from "../api/useLiveRefresh";
import { RUN_STATES, isTerminal } from "../api/types";
import { EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { stateLabel, t, triggerLabel } from "../i18n";
import { useNow } from "../utils/useNow";
import { formatDateTime, formatDuration, shortId } from "../utils/format";
import { isPeriodInverted, parseDateInput, periodToRange } from "../utils/period";

type FilterKey = "pipeline" | "state" | "from" | "to";
const RUN_EVENTS = ["run.state"] as const;

export function RunsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const pipeline = searchParams.get("pipeline") ?? "";
  const state = searchParams.get("state") ?? "";
  // período em datas locais (AAAA-MM-DD), inclusivo dos dois lados; convertido para since/until da API
  const from = parseDateInput(searchParams.get("from")) ? (searchParams.get("from") ?? "") : "";
  const to = parseDateInput(searchParams.get("to")) ? (searchParams.get("to") ?? "") : "";
  const range = periodToRange(from, to);
  const inverted = isPeriodInverted(from, to);
  const pipelines = usePipelines();
  const runs = useRunsInfinite({
    pipeline: pipeline || undefined,
    state: state || undefined,
    since: range.since,
    until: range.until,
  });
  const items = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const anyLive = items.some((run) => !isTerminal(run.state));
  useNow(anyLive);

  // runs novos (inclusive os criados pelo agendador) e mudanças de estado aparecem sem recarregar
  const queryClient = useQueryClient();
  useLiveRefresh(serverEventsPath(), RUN_EVENTS, () => {
    void queryClient.invalidateQueries({ queryKey: [...queryKeys.runsRoot, "list"] });
  });

  function update(changes: Partial<Record<FilterKey, string>>) {
    const next = new URLSearchParams(searchParams);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setSearchParams(next, { replace: true });
  }

  return (
    <>
      <PageHeader title={t("runs.title")} subtitle={t("runs.subtitle")} />

      <div className="filters" data-testid="runs-filters">
        <label className="field field-inline">
          <span>{t("runs.filter.pipeline")}</span>
          <select value={pipeline} onChange={(e) => update({ pipeline: e.target.value })} data-testid="filter-pipeline">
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
          <select value={state} onChange={(e) => update({ state: e.target.value })} data-testid="filter-state">
            <option value="">{t("runs.filter.allStates")}</option>
            {RUN_STATES.map((s) => (
              <option key={s} value={s}>
                {stateLabel(s)}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="filter-period" data-testid="filter-period">
          <legend className="sr-only">{t("runs.filter.period")}</legend>
          <span className="filter-period-label" aria-hidden="true">
            {t("runs.filter.period")}
          </span>
          <label className="field field-inline">
            <span>{t("runs.filter.from")}</span>
            <input
              type="date"
              value={from}
              max={to || undefined}
              onChange={(e) => update({ from: e.target.value })}
              data-testid="filter-from"
            />
          </label>
          <label className="field field-inline">
            <span>{t("runs.filter.to")}</span>
            <input
              type="date"
              value={to}
              min={from || undefined}
              onChange={(e) => update({ to: e.target.value })}
              data-testid="filter-to"
            />
          </label>
          {(from || to) && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => update({ from: "", to: "" })}
              data-testid="filter-period-clear"
            >
              {t("runs.filter.clearPeriod")}
            </button>
          )}
        </fieldset>
      </div>
      {inverted && (
        <div className="alert alert-warn" role="status" data-testid="filter-period-inverted">
          {t("runs.filter.inverted")}
        </div>
      )}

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
                    <td>{formatDuration(run.started_at, run.finished_at, !isTerminal(run.state))}</td>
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
