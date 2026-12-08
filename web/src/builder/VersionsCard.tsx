import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { api, describeError } from "../api/client";
import { useVersions } from "../api/queries";
import { Card } from "../components/ui";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";

/** Histórico de versões com a diferença entre duas delas (S3-08). */
export function VersionsCard({ name }: { name: string }) {
  const versions = useVersions(name);
  const list = versions.data ?? [];
  const latest = list.length > 0 ? Math.max(...list.map((v) => v.number)) : null;
  const [from, setFrom] = useState<number | null>(null);
  const [to, setTo] = useState<number | null>(null);
  const ids = { from: useId(), to: useId() };

  // por padrão: a versão anterior contra a mais nova
  useEffect(() => {
    if (latest == null) return;
    setTo(latest);
    setFrom(latest > 1 ? latest - 1 : latest);
  }, [latest]);

  const diff = useQuery({
    queryKey: ["pipelines", name, "diff", from, to],
    queryFn: () => api.diffVersions(name, from as number, to as number),
    enabled: from != null && to != null && from !== to,
    staleTime: Infinity,
  });

  if (list.length === 0) return null;
  const sorted = [...list].sort((a, b) => b.number - a.number);
  const d = diff.data?.diff;
  const items = (label: string, values: string[], testId: string) => (
    <div className="diff-group" data-testid={testId}>
      <b>{label}:</b>{" "}
      {values.length === 0 ? <span className="muted">{t("builder.versions.none")}</span> : values.join(", ")}
    </div>
  );

  return (
    <Card title={t("builder.versions.title")} className="versions-card">
      <ol className="versions-list" data-testid="versions-list">
        {sorted.map((v) => (
          <li key={v.number}>
            <b>v{v.number}</b> <span className="muted">{formatDateTime(v.created_at)}</span>{" "}
            <span className="muted">· {t("pipeline.graph.tasks", { count: v.task_count })}</span>
          </li>
        ))}
      </ol>
      {list.length > 1 && (
        <div className="versions-compare">
          <div className="field-row">
            <div className="field">
              <label htmlFor={ids.from}>{t("builder.versions.from")}</label>
              <select
                id={ids.from}
                value={from ?? ""}
                data-testid="diff-from"
                onChange={(e) => setFrom(Number(e.target.value))}
              >
                {sorted.map((v) => (
                  <option key={v.number} value={v.number}>
                    v{v.number}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor={ids.to}>{t("builder.versions.to")}</label>
              <select
                id={ids.to}
                value={to ?? ""}
                data-testid="diff-to"
                onChange={(e) => setTo(Number(e.target.value))}
              >
                {sorted.map((v) => (
                  <option key={v.number} value={v.number}>
                    v{v.number}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div data-testid="versions-diff" aria-live="polite">
            {from === to ? (
              <p className="muted">{t("builder.versions.same")}</p>
            ) : diff.isError ? (
              <p className="field-error">{describeError(diff.error)}</p>
            ) : d ? (
              d.added.length + d.removed.length + d.changed.length === 0 ? (
                <p className="muted">{t("builder.versions.same")}</p>
              ) : (
                <>
                  {items(t("builder.versions.added"), d.added, "diff-added")}
                  {items(t("builder.versions.removed"), d.removed, "diff-removed")}
                  {items(t("builder.versions.changed"), d.changed, "diff-changed")}
                </>
              )
            ) : (
              <p className="muted">…</p>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
