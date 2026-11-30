import { useId, useMemo, useState, type FormEvent } from "react";
import { validationMessage } from "../api/client";
import { useCreateSchedule, useSchedulePreview, useUpdateSchedule } from "../api/queries";
import {
  MISSED_POLICIES,
  OVERLAP_POLICIES,
  type MissedPolicy,
  type OverlapPolicy,
  type PipelineOut,
  type ScheduleOut,
} from "../api/types";
import { t, type MessageKey } from "../i18n";
import { formatDateTime } from "../utils/format";
import {
  browserTimezone,
  describeFire,
  LOCAL_TIMEZONE,
  missedPolicyHint,
  missedPolicyLabel,
  overlapPolicyHint,
  overlapPolicyLabel,
  timezoneLabel,
  timezoneOptions,
} from "../utils/schedule";
import { useDebouncedValue } from "../utils/useDebouncedValue";

const OTHER_TZ = "__other__";

/** Atalhos de cron comuns (preenchem o campo; a pessoa pode ajustar). */
const CRON_EXAMPLES: Array<{ cron: string; key: MessageKey }> = [
  { cron: "* * * * *", key: "schedule.example.everyMinute" },
  { cron: "*/5 * * * *", key: "schedule.example.every5" },
  { cron: "0 * * * *", key: "schedule.example.hourly" },
  { cron: "0 6 * * *", key: "schedule.example.daily6" },
  { cron: "0 8 * * 1-5", key: "schedule.example.weekdays8" },
];

interface Props {
  pipeline: PipelineOut;
  /** Ref da pipeline usada na URL (nome ou id), para atualizar o cache do detalhe. */
  pipelineRef: string;
  /** Sem `schedule`: cria um agendamento manual. Com `schedule`: edita esse agendamento. */
  schedule?: ScheduleOut;
  onDone: () => void;
}

function asMissed(value: string): MissedPolicy {
  return (MISSED_POLICIES as string[]).includes(value) ? (value as MissedPolicy) : "skip";
}

function asOverlap(value: string): OverlapPolicy {
  return (OVERLAP_POLICIES as string[]).includes(value) ? (value as OverlapPolicy) : "skip";
}

/**
 * Formulário de agendamento (S2-01): cron com prévia ao vivo dos próximos 3 disparos (ou a mensagem
 * de erro do servidor), fuso, políticas de disparos perdidos e de sobreposição.
 */
export function ScheduleForm({ pipeline, pipelineRef, schedule, onDone }: Props) {
  const editing = schedule != null;
  const ids = useId();
  const tzOptions = useMemo(() => timezoneOptions(browserTimezone()), []);
  const initialTz = schedule?.timezone ?? LOCAL_TIMEZONE;
  const initialKnown = tzOptions.includes(initialTz);

  const [cron, setCron] = useState(schedule?.cron ?? "");
  const [tzChoice, setTzChoice] = useState(initialKnown ? initialTz : OTHER_TZ);
  const [tzCustom, setTzCustom] = useState(initialKnown ? "" : initialTz);
  const [missed, setMissed] = useState<MissedPolicy>(asMissed(schedule?.missed_policy ?? "skip"));
  const [overlap, setOverlap] = useState<OverlapPolicy>(asOverlap(schedule?.overlap_policy ?? "skip"));
  const [maxCatchup, setMaxCatchup] = useState(String(schedule?.max_catchup ?? 10));

  const timezone = tzChoice === OTHER_TZ ? tzCustom.trim() : tzChoice;
  const tzMissing = tzChoice === OTHER_TZ && timezone === "";

  const debouncedCron = useDebouncedValue(cron.trim());
  const debouncedTz = useDebouncedValue(timezone);
  const settled = debouncedCron === cron.trim() && debouncedTz === timezone;
  const preview = useSchedulePreview(tzMissing ? "" : debouncedCron, debouncedTz);

  const create = useCreateSchedule(pipelineRef);
  const update = useUpdateSchedule(pipelineRef);
  const mutation = editing ? update : create;

  const catchupNumber = Number(maxCatchup);
  const catchupValid = Number.isInteger(catchupNumber) && catchupNumber >= 1 && catchupNumber <= 1000;
  const previewOk = settled && !tzMissing && cron.trim() !== "" && preview.isSuccess;
  const canSubmit = previewOk && (missed !== "run_all" || catchupValid) && !mutation.isPending;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSubmit) return;
    const body = {
      cron: cron.trim(),
      timezone,
      missed_policy: missed,
      overlap_policy: overlap,
      ...(missed === "run_all" ? { max_catchup: catchupNumber } : {}),
    };
    if (schedule) {
      update.mutate({ id: schedule.id, patch: body }, { onSuccess: () => onDone() });
    } else {
      create.mutate({ pipeline: pipeline.id, enabled: true, ...body }, { onSuccess: () => onDone() });
    }
  }

  let previewContent;
  if (cron.trim() === "") {
    previewContent = <span className="muted">{t("schedule.form.previewEmpty")}</span>;
  } else if (tzMissing) {
    previewContent = <span className="muted">{t("schedule.form.tzMissing")}</span>;
  } else if (!settled || preview.isPending) {
    previewContent = <span className="muted">{t("schedule.form.validating")}</span>;
  } else if (preview.isError) {
    previewContent = (
      <span className="error-inline" role="alert" data-testid="schedule-preview-error">
        {validationMessage(preview.error)}
      </span>
    );
  } else {
    previewContent = (
      <>
        <span className="preview-label">{t("schedule.form.previewTitle")}</span>
        <ol className="fire-list" data-testid="schedule-preview-list">
          {preview.data.upcoming.map((fire) => (
            <li key={fire}>
              <time dateTime={fire} title={formatDateTime(fire)}>
                {describeFire(fire)}
              </time>
            </li>
          ))}
        </ol>
      </>
    );
  }

  return (
    <form
      className="schedule-form"
      onSubmit={submit}
      data-testid={editing ? "schedule-edit-form" : "schedule-form"}
      aria-label={editing ? t("schedule.form.editTitle") : t("schedule.form.createTitle")}
      noValidate
    >
      <h3 className="form-title">{editing ? t("schedule.form.editTitle") : t("schedule.form.createTitle")}</h3>

      {schedule?.source === "definition" && (
        <div className="alert alert-warn" role="note" data-testid="schedule-definition-warning">
          {t("schedule.form.definitionWarning")}
        </div>
      )}

      <div className="form-grid">
        <div className="field">
          <label htmlFor={`${ids}-cron`}>{t("schedule.form.cron")}</label>
          <input
            id={`${ids}-cron`}
            className="input-mono"
            value={cron}
            onChange={(e) => setCron(e.target.value)}
            placeholder="0 6 * * *"
            autoComplete="off"
            spellCheck={false}
            aria-describedby={`${ids}-cron-hint ${ids}-preview`}
            aria-invalid={settled && preview.isError ? true : undefined}
            data-testid="schedule-cron"
          />
          <small className="field-hint" id={`${ids}-cron-hint`}>
            {t("schedule.form.cronHint")}
          </small>
          <div className="cron-examples" role="group" aria-label={t("schedule.form.examples")}>
            {CRON_EXAMPLES.map((example) => (
              <button
                key={example.cron}
                type="button"
                className="chip chip-button"
                onClick={() => setCron(example.cron)}
                title={example.cron}
              >
                {t(example.key)}
              </button>
            ))}
          </div>
        </div>

        <div className="field">
          <label htmlFor={`${ids}-tz`}>{t("schedule.form.timezone")}</label>
          <select
            id={`${ids}-tz`}
            value={tzChoice}
            onChange={(e) => setTzChoice(e.target.value)}
            data-testid="schedule-timezone"
          >
            {tzOptions.map((tz) => (
              <option key={tz} value={tz}>
                {timezoneLabel(tz)}
              </option>
            ))}
            <option value={OTHER_TZ}>{t("schedule.form.tzOther")}</option>
          </select>
          {tzChoice === OTHER_TZ && (
            <input
              className="input-mono"
              value={tzCustom}
              onChange={(e) => setTzCustom(e.target.value)}
              placeholder="America/Sao_Paulo"
              aria-label={t("schedule.form.tzCustom")}
              autoComplete="off"
              spellCheck={false}
              data-testid="schedule-timezone-custom"
            />
          )}
          <small className="field-hint">{t("schedule.form.tzHint")}</small>
        </div>

        <div className="field">
          <label htmlFor={`${ids}-missed`}>{t("schedule.form.missed")}</label>
          <select
            id={`${ids}-missed`}
            value={missed}
            onChange={(e) => setMissed(asMissed(e.target.value))}
            aria-describedby={`${ids}-missed-hint`}
            data-testid="schedule-missed"
          >
            {MISSED_POLICIES.map((policy) => (
              <option key={policy} value={policy}>
                {missedPolicyLabel(policy)}
              </option>
            ))}
          </select>
          <small className="field-hint" id={`${ids}-missed-hint`}>
            {missedPolicyHint(missed)}
          </small>
        </div>

        <div className="field">
          <label htmlFor={`${ids}-overlap`}>{t("schedule.form.overlap")}</label>
          <select
            id={`${ids}-overlap`}
            value={overlap}
            onChange={(e) => setOverlap(asOverlap(e.target.value))}
            aria-describedby={`${ids}-overlap-hint`}
            data-testid="schedule-overlap"
          >
            {OVERLAP_POLICIES.map((policy) => (
              <option key={policy} value={policy}>
                {overlapPolicyLabel(policy)}
              </option>
            ))}
          </select>
          <small className="field-hint" id={`${ids}-overlap-hint`}>
            {overlapPolicyHint(overlap)}
          </small>
        </div>

        {missed === "run_all" && (
          <div className="field">
            <label htmlFor={`${ids}-catchup`}>{t("schedule.form.maxCatchup")}</label>
            <input
              id={`${ids}-catchup`}
              type="number"
              min={1}
              max={1000}
              step={1}
              value={maxCatchup}
              onChange={(e) => setMaxCatchup(e.target.value)}
              aria-invalid={!catchupValid ? true : undefined}
              data-testid="schedule-max-catchup"
            />
            <small className={catchupValid ? "field-hint" : "field-hint error-inline"}>
              {catchupValid ? t("schedule.form.maxCatchupHint") : t("schedule.form.maxCatchupInvalid")}
            </small>
          </div>
        )}
      </div>

      <div className="schedule-preview" id={`${ids}-preview`} aria-live="polite" data-testid="schedule-preview">
        {previewContent}
      </div>

      {mutation.isError && (
        <div className="alert alert-error" role="alert" data-testid="schedule-form-error">
          {validationMessage(mutation.error)}
        </div>
      )}

      <div className="form-actions">
        <button type="submit" className="btn btn-primary" disabled={!canSubmit} data-testid="schedule-submit">
          {mutation.isPending
            ? t("schedule.form.saving")
            : editing
              ? t("schedule.form.save")
              : t("schedule.form.create")}
        </button>
        <button type="button" className="btn btn-ghost" onClick={onDone} disabled={mutation.isPending}>
          {t("schedule.form.cancel")}
        </button>
      </div>
    </form>
  );
}
