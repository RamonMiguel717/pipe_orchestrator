import { useState } from "react";
import { ApiError, describeError } from "../api/client";
import { useCancelRun } from "../api/queries";
import type { RunOut } from "../api/types";
import { t } from "../i18n";
import { ConfirmDialog } from "./ConfirmDialog";

/**
 * Botão "Cancelar" do detalhe do run (S2-08). Só é montado enquanto o run está PENDING/RUNNING.
 * Depois do 202 o detalhe segue ao vivo; com `result: "requested"` o botão fica em "Cancelando…"
 * até o estado final chegar pelo SSE.
 */
export function CancelRunButton({ run }: { run: RunOut }) {
  const [confirming, setConfirming] = useState(false);
  const mutation = useCancelRun(run.id);
  const requested = mutation.isSuccess;
  const busy = mutation.isPending || requested;
  // 409 = o run terminou antes do pedido chegar: não é erro para a pessoa, o detalhe se atualiza sozinho
  const finishedMeanwhile = mutation.error instanceof ApiError && mutation.error.status === 409;

  return (
    <span className="run-button">
      <button
        type="button"
        className="btn btn-danger-outline"
        onClick={() => setConfirming(true)}
        disabled={busy}
        aria-busy={busy || undefined}
        data-testid="cancel-run"
      >
        <span aria-hidden="true" className="btn-icon">
          ■
        </span>
        {busy ? t("run.cancel.pending") : t("run.cancel")}
      </button>
      {mutation.isError && !finishedMeanwhile && (
        <span className="error-inline" role="alert">
          {t("run.cancel.failed", { message: describeError(mutation.error) })}
        </span>
      )}
      {confirming && (
        <ConfirmDialog
          title={t("run.cancel.title")}
          confirmLabel={t("run.cancel.confirm")}
          dismissLabel={t("run.cancel.dismiss")}
          danger
          testId="cancel-run-dialog"
          onDismiss={() => setConfirming(false)}
          onConfirm={() => {
            setConfirming(false);
            mutation.mutate();
          }}
        >
          <p>{run.state === "PENDING" ? t("run.cancel.bodyPending") : t("run.cancel.bodyRunning")}</p>
        </ConfirmDialog>
      )}
    </span>
  );
}
