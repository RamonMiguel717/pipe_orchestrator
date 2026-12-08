import { useId, useState, type FormEvent } from "react";
import { validationMessage } from "../api/client";
import { useAlertChannels, useAlerts, useCreateAlert, useDeleteAlert, useTestAlert } from "../api/queries";
import type { AlertDeliveryOut } from "../api/types";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";
import { Card, ErrorBox, Loading } from "./ui";

function channelLabel(name: string): string {
  if (name === "email") return t("alerts.channel.email");
  if (name === "webhook") return t("alerts.channel.webhook");
  return name;
}

function TestResult({ result }: { result: AlertDeliveryOut }) {
  return result.status === "sent" ? (
    <span className="alert-test ok" role="status" data-testid="alert-test-result">
      {t("alerts.testSent")}
    </span>
  ) : (
    <span className="alert-test bad" role="alert" data-testid="alert-test-result">
      {t("alerts.testFailed", { error: result.error ?? "" })}
    </span>
  );
}

/** Regras de alerta da pipeline (S4-02): avisa por e-mail ou webhook quando um run falha. */
export function AlertsCard({ pipelineRef }: { pipelineRef: string }) {
  const rules = useAlerts(pipelineRef);
  const channels = useAlertChannels();
  const create = useCreateAlert(pipelineRef);
  const remove = useDeleteAlert(pipelineRef);
  const test = useTestAlert();
  const [channel, setChannel] = useState("email");
  const [target, setTarget] = useState("");
  const [results, setResults] = useState<Record<string, AlertDeliveryOut>>({});
  const ids = { channel: useId(), target: useId(), error: useId() };

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate({ channel, target: target.trim() }, { onSuccess: () => setTarget("") });
  }

  function runTest(id: string) {
    test.mutate(id, { onSuccess: (res) => setResults((prev) => ({ ...prev, [id]: res })) });
  }

  return (
    <Card title={t("alerts.title")} className="alerts-card">
      <p className="muted card-hint">{t("alerts.hint")}</p>
      {rules.isPending ? (
        <Loading />
      ) : rules.isError ? (
        <ErrorBox error={rules.error} onRetry={() => void rules.refetch()} />
      ) : rules.data.length === 0 ? (
        <p className="muted" data-testid="alerts-empty">
          {t("alerts.empty")}
        </p>
      ) : (
        <table className="table table-compact" data-testid="alerts-table">
          <thead>
            <tr>
              <th>{t("alerts.col.channel")}</th>
              <th>{t("alerts.col.target")}</th>
              <th>{t("alerts.col.created")}</th>
              <th className="cell-actions">{t("pipelines.col.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {rules.data.map((rule) => (
              <tr key={rule.id} data-testid={`alert-row-${rule.id}`}>
                <td>{channelLabel(rule.channel)}</td>
                <td>
                  <code className="break">{rule.target}</code>
                  {results[rule.id] && (
                    <div>
                      <TestResult result={results[rule.id]!} />
                    </div>
                  )}
                </td>
                <td>{formatDateTime(rule.created_at)}</td>
                <td className="cell-actions">
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => runTest(rule.id)}
                    disabled={test.isPending}
                    data-testid={`alert-test-${rule.id}`}
                  >
                    {t("alerts.test")}
                  </button>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm btn-danger-text"
                    onClick={() => remove.mutate(rule.id)}
                    disabled={remove.isPending}
                    aria-label={t("alerts.removeLabel", { target: rule.target })}
                  >
                    {t("alerts.remove")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <form className="rule-form" onSubmit={submit} data-testid="alert-form">
        <label htmlFor={ids.channel}>{t("alerts.col.channel")}</label>
        <select id={ids.channel} value={channel} onChange={(e) => setChannel(e.target.value)}>
          {(
            channels.data ?? [
              { name: "email", plugin: null },
              { name: "webhook", plugin: null },
            ]
          ).map((c) => (
            <option key={c.name} value={c.name}>
              {channelLabel(c.name)}
            </option>
          ))}
        </select>
        <label htmlFor={ids.target}>{t("alerts.col.target")}</label>
        <input
          id={ids.target}
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          placeholder={channel === "email" ? t("alerts.placeholder.email") : t("alerts.placeholder.webhook")}
          aria-invalid={create.isError || undefined}
          aria-describedby={create.isError ? ids.error : undefined}
          className="grow"
        />
        <button type="submit" className="btn btn-primary btn-sm" disabled={!target.trim() || create.isPending}>
          {t("alerts.add")}
        </button>
      </form>
      {create.isError && (
        <p className="field-error" id={ids.error} role="alert">
          {validationMessage(create.error)}
        </p>
      )}
      {test.isError && (
        <p className="field-error" role="alert">
          {validationMessage(test.error)}
        </p>
      )}
    </Card>
  );
}
