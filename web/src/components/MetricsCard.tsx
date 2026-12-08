import { usePipelineMetrics } from "../api/queries";
import type { MetricsOut } from "../api/types";
import { t } from "../i18n";
import { formatDurationMs } from "../utils/format";
import { Card, ErrorBox, KeyValue, Loading } from "./ui";

const percent = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 1 });

/** "75%" ou "—" sem runs com sucesso nem falha. */
export function formatRate(rate: number | null | undefined): string {
  return rate == null ? t("common.empty") : percent.format(rate);
}

/** Duração em segundos (métricas) no mesmo formato do resto da interface. */
export function formatSeconds(seconds: number | null | undefined): string {
  return seconds == null ? t("common.empty") : formatDurationMs(seconds * 1000);
}

/** Taxa com o detalhe de quantos runs entraram na conta. */
export function RateCell({ metrics }: { metrics: MetricsOut }) {
  const decided = metrics.success + metrics.failed;
  return (
    <span
      className={`metric-rate${metrics.success_rate != null && metrics.success_rate < 1 ? " metric-rate-bad" : ""}`}
      title={t("metrics.rateTitle", { success: metrics.success, total: decided, cancelled: metrics.cancelled })}
      data-testid={`metric-rate-${metrics.pipeline}`}
    >
      {formatRate(metrics.success_rate)}
    </span>
  );
}

/** Quadro de métricas no detalhe da pipeline (o mesmo cálculo da Visão geral, DoR-15). */
export function MetricsCard({ pipeline }: { pipeline: string }) {
  const metrics = usePipelineMetrics(pipeline);
  return (
    <Card title={t("metrics.title")} className="metrics-card">
      {metrics.isPending ? (
        <Loading />
      ) : metrics.isError ? (
        <ErrorBox error={metrics.error} onRetry={() => void metrics.refetch()} />
      ) : metrics.data.last === 0 ? (
        <p className="muted" data-testid="metrics-empty">
          {t("metrics.empty")}
        </p>
      ) : (
        <div data-testid="pipeline-metrics">
          <KeyValue
            items={[
              { label: t("metrics.col.rate"), value: <RateCell metrics={metrics.data} /> },
              { label: t("metrics.col.p50"), value: formatSeconds(metrics.data.p50_s) },
              { label: t("metrics.col.p95"), value: formatSeconds(metrics.data.p95_s) },
              { label: t("metrics.col.queued"), value: metrics.data.queued },
              { label: t("metrics.col.running"), value: metrics.data.running },
            ]}
          />
          <p className="muted metrics-basis">{t("metrics.basis", { count: metrics.data.last })}</p>
        </div>
      )}
    </Card>
  );
}
