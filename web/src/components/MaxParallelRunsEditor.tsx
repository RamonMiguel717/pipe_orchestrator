import { useEffect, useState, type FormEvent } from "react";
import { validationMessage } from "../api/client";
import { usePatchPipeline } from "../api/queries";
import type { PipelineOut } from "../api/types";
import { t } from "../i18n";

export const MAX_PARALLEL_MIN = 1;
export const MAX_PARALLEL_MAX = 100;

export function parseMaxParallel(value: string): number | null {
  if (!/^\s*\d+\s*$/.test(value)) return null;
  const n = Number(value);
  return n >= MAX_PARALLEL_MIN && n <= MAX_PARALLEL_MAX ? n : null;
}

/** "Runs simultâneos" da pipeline (PATCH /pipelines/{ref} max_parallel_runs). */
export function MaxParallelRunsEditor({ pipeline, pipelineRef }: { pipeline: PipelineOut; pipelineRef: string }) {
  const [value, setValue] = useState(String(pipeline.max_parallel_runs));
  const [saved, setSaved] = useState(false);
  const mutation = usePatchPipeline(pipelineRef);

  useEffect(() => {
    setValue(String(pipeline.max_parallel_runs));
  }, [pipeline.max_parallel_runs]);

  const parsed = parseMaxParallel(value);
  const changed = parsed != null && parsed !== pipeline.max_parallel_runs;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (parsed == null || !changed) return;
    setSaved(false);
    mutation.mutate({ max_parallel_runs: parsed }, { onSuccess: () => setSaved(true) });
  }

  return (
    <form
      className="inline-form"
      onSubmit={submit}
      title={t("pipeline.maxParallel.hint")}
      data-testid="max-parallel-form"
    >
      <input
        type="number"
        min={MAX_PARALLEL_MIN}
        max={MAX_PARALLEL_MAX}
        step={1}
        value={value}
        onChange={(e) => {
          setValue(e.target.value);
          setSaved(false);
        }}
        aria-label={t("pipeline.maxParallel")}
        aria-invalid={parsed == null ? true : undefined}
        className="input-narrow"
        data-testid="max-parallel-input"
      />
      <button
        type="submit"
        className="btn btn-sm"
        disabled={!changed || mutation.isPending}
        data-testid="max-parallel-save"
      >
        {mutation.isPending ? t("pipeline.maxParallel.saving") : t("pipeline.maxParallel.save")}
      </button>
      {parsed == null ? (
        <span className="error-inline" role="alert">
          {t("pipeline.maxParallel.invalid")}
        </span>
      ) : mutation.isError ? (
        <span className="error-inline" role="alert">
          {validationMessage(mutation.error)}
        </span>
      ) : saved && !changed ? (
        <span className="muted" role="status" data-testid="max-parallel-saved">
          {t("pipeline.maxParallel.saved")}
        </span>
      ) : null}
    </form>
  );
}
