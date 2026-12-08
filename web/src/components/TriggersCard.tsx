import { useId, useState, type FormEvent } from "react";
import { hookUrl, validationMessage } from "../api/client";
import { useCreateTrigger, useDeleteTrigger, usePipelines, useTriggers } from "../api/queries";
import type { TriggerOut } from "../api/types";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";
import { Card, ErrorBox, Loading } from "./ui";

function describe(trigger: TriggerOut): string {
  if (trigger.kind === "webhook") return t("triggers.kind.webhook");
  return t(trigger.on === "any" ? "triggers.after.any" : "triggers.after.success", {
    upstream: trigger.upstream ?? "",
  });
}

/** Gatilhos da pipeline (S4-11): webhook de entrada e "ao concluir outra pipeline". */
export function TriggersCard({ pipeline, pipelineRef }: { pipeline: string; pipelineRef: string }) {
  const triggers = useTriggers(pipelineRef);
  const pipelines = usePipelines();
  const create = useCreateTrigger(pipelineRef);
  const remove = useDeleteTrigger(pipelineRef);
  const [upstream, setUpstream] = useState("");
  const [on, setOn] = useState<"success" | "any">("success");
  const [newUrl, setNewUrl] = useState<string | null>(null);
  const ids = { upstream: useId(), on: useId(), error: useId() };
  const others = (pipelines.data ?? []).filter((p) => p.name !== pipeline);

  function createWebhook() {
    setNewUrl(null);
    create.mutate({ kind: "webhook" }, { onSuccess: (tr) => tr.token && setNewUrl(hookUrl(pipeline, tr.token)) });
  }

  function submitAfter(event: FormEvent) {
    event.preventDefault();
    if (!upstream) return;
    create.mutate({ kind: "after_pipeline", upstream, on }, { onSuccess: () => setUpstream("") });
  }

  return (
    <Card
      title={t("triggers.title")}
      className="triggers-card"
      actions={
        <button
          type="button"
          className="btn btn-sm"
          onClick={createWebhook}
          disabled={create.isPending}
          data-testid="trigger-new-webhook"
        >
          {t("triggers.newWebhook")}
        </button>
      }
    >
      <p className="muted card-hint">{t("triggers.hint")}</p>
      {newUrl && (
        <div className="callout callout-warn" role="status" data-testid="trigger-new-url">
          <strong>{t("triggers.urlOnce")}</strong>
          <code className="break">{newUrl}</code>
          <span className="muted">{t("triggers.urlHowTo")}</span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => void navigator.clipboard?.writeText(newUrl)}
          >
            {t("triggers.copy")}
          </button>
        </div>
      )}
      {triggers.isPending ? (
        <Loading />
      ) : triggers.isError ? (
        <ErrorBox error={triggers.error} onRetry={() => void triggers.refetch()} />
      ) : triggers.data.length === 0 ? (
        <p className="muted" data-testid="triggers-empty">
          {t("triggers.empty")}
        </p>
      ) : (
        <table className="table table-compact" data-testid="triggers-table">
          <thead>
            <tr>
              <th>{t("triggers.col.kind")}</th>
              <th>{t("triggers.col.detail")}</th>
              <th>{t("triggers.col.created")}</th>
              <th className="cell-actions">{t("pipelines.col.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {triggers.data.map((tr) => (
              <tr key={tr.id} data-testid={`trigger-row-${tr.id}`}>
                <td>{describe(tr)}</td>
                <td>
                  {tr.kind === "webhook" ? (
                    <code>{tr.path}</code>
                  ) : (
                    <span className="muted">{t("triggers.parentHint")}</span>
                  )}
                </td>
                <td>{formatDateTime(tr.created_at)}</td>
                <td className="cell-actions">
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm btn-danger-text"
                    onClick={() => remove.mutate(tr.id)}
                    disabled={remove.isPending}
                  >
                    {t("triggers.remove")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <form className="rule-form" onSubmit={submitAfter} data-testid="trigger-after-form">
        <label htmlFor={ids.upstream}>{t("triggers.afterLabel")}</label>
        <select id={ids.upstream} value={upstream} onChange={(e) => setUpstream(e.target.value)} className="grow">
          <option value="">{t("triggers.choose")}</option>
          {others.map((p) => (
            <option key={p.id} value={p.name}>
              {p.name}
            </option>
          ))}
        </select>
        <label htmlFor={ids.on}>{t("triggers.onLabel")}</label>
        <select id={ids.on} value={on} onChange={(e) => setOn(e.target.value as "success" | "any")}>
          <option value="success">{t("triggers.on.success")}</option>
          <option value="any">{t("triggers.on.any")}</option>
        </select>
        <button type="submit" className="btn btn-primary btn-sm" disabled={!upstream || create.isPending}>
          {t("triggers.add")}
        </button>
      </form>
      {create.isError && (
        <p className="field-error" id={ids.error} role="alert" data-testid="trigger-error">
          {validationMessage(create.error)}
        </p>
      )}
    </Card>
  );
}
