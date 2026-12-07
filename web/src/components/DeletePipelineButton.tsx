import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { describeError } from "../api/client";
import { useDeletePipeline } from "../api/queries";
import { t } from "../i18n";
import { ConfirmDialog } from "./ConfirmDialog";

/**
 * "Excluir pipeline" do detalhe: pede confirmação, apaga no servidor e volta para a lista.
 * O erro (por exemplo 409, run em andamento) aparece dentro do diálogo, que continua aberto.
 */
export function DeletePipelineButton({ name, pipelineRef }: { name: string; pipelineRef: string }) {
  const [confirming, setConfirming] = useState(false);
  const mutation = useDeletePipeline(pipelineRef);
  const navigate = useNavigate();

  return (
    <>
      <button
        type="button"
        className="btn btn-danger-outline"
        onClick={() => {
          mutation.reset();
          setConfirming(true);
        }}
        data-testid="delete-pipeline"
      >
        {t("pipeline.delete")}
      </button>
      {confirming && (
        <ConfirmDialog
          title={t("pipeline.delete.title", { name })}
          confirmLabel={mutation.isPending ? t("pipeline.delete.pending") : t("pipeline.delete.confirm")}
          dismissLabel={t("pipeline.delete.dismiss")}
          danger
          busy={mutation.isPending}
          testId="delete-pipeline-dialog"
          onDismiss={() => setConfirming(false)}
          onConfirm={() =>
            mutation.mutate(undefined, {
              onSuccess: () => navigate("/pipelines", { replace: true }),
            })
          }
        >
          <p>{t("pipeline.delete.body")}</p>
          <p className="muted">{t("pipeline.delete.bodyKeep")}</p>
          {mutation.isError && (
            <p className="error-inline" role="alert" data-testid="delete-pipeline-error">
              {t("pipeline.delete.failed", { message: describeError(mutation.error) })}
            </p>
          )}
        </ConfirmDialog>
      )}
    </>
  );
}
