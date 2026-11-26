import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { describeError } from "../api/client";
import { useCreateRun } from "../api/queries";
import { t } from "../i18n";

interface Props {
  pipeline: string;
  params?: Record<string, unknown>;
  label?: string;
  size?: "sm" | "md";
}

/** Botão "Executar": cria o run (POST /runs) e leva ao detalhe (S0-42). */
export function RunButton({ pipeline, params, label, size = "md" }: Props) {
  const navigate = useNavigate();
  const mutation = useCreateRun();
  const [error, setError] = useState<string | null>(null);

  function start() {
    setError(null);
    mutation.mutate(
      { pipeline, params: params ?? {}, trigger: "manual" },
      {
        onSuccess: (run) => navigate(`/runs/${encodeURIComponent(run.id)}`),
        onError: (err) => setError(describeError(err)),
      },
    );
  }

  return (
    <span className="run-button">
      <button
        type="button"
        className={`btn btn-primary${size === "sm" ? " btn-sm" : ""}`}
        onClick={start}
        disabled={mutation.isPending}
        data-testid={`run-button-${pipeline}`}
      >
        <span aria-hidden="true" className="btn-icon">
          ▶
        </span>
        {mutation.isPending ? t("action.running") : (label ?? t("action.run"))}
      </button>
      {error && (
        <span className="error-inline" role="alert">
          {t("action.runFailed", { message: error })}
        </span>
      )}
    </span>
  );
}
