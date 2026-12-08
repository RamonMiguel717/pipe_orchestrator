import { useState } from "react";
import { describeError } from "../api/client";
import { useDeleteSchedule, useSchedules, useUpdateSchedule } from "../api/queries";
import type { PipelineOut, ScheduleOut } from "../api/types";
import { t } from "../i18n";
import { formatDateTime } from "../utils/format";
import {
  describeFire,
  missedPolicyHint,
  missedPolicyLabel,
  overlapPolicyHint,
  overlapPolicyLabel,
  scheduleSourceHint,
  scheduleSourceLabel,
  timezoneLabel,
} from "../utils/schedule";
import { useNow } from "../utils/useNow";
import { ConfirmDialog } from "./ConfirmDialog";
import { ScheduleForm } from "./ScheduleForm";
import { Card, ErrorBox, Loading } from "./ui";

export function ScheduleSourceBadge({ source }: { source: string }) {
  return (
    <span
      className={`chip origin schedule-source-${source}`}
      title={scheduleSourceHint(source) || undefined}
      data-testid="schedule-source"
      data-source={source}
    >
      {scheduleSourceLabel(source)}
    </span>
  );
}

function FireTime({ value, now }: { value: string; now: Date }) {
  return (
    <time dateTime={value} title={formatDateTime(value)}>
      {describeFire(value, now)}
    </time>
  );
}

interface ItemProps {
  schedule: ScheduleOut;
  pipeline: PipelineOut;
  pipelineRef: string;
  now: Date;
  editing: boolean;
  onEdit: () => void;
  onCloseEdit: () => void;
  onDelete: () => void;
}

function ScheduleItem({ schedule, pipeline, pipelineRef, now, editing, onEdit, onCloseEdit, onDelete }: ItemProps) {
  const toggle = useUpdateSchedule(pipelineRef);
  const enabled = schedule.enabled;
  const fromCode = schedule.source === "definition";

  return (
    <li
      className={`schedule-item${enabled ? "" : " is-disabled"}`}
      data-testid={`schedule-${schedule.id}`}
      data-schedule-id={schedule.id}
      data-source={schedule.source}
      data-enabled={enabled ? "true" : "false"}
    >
      <div className="schedule-row">
        <div className="schedule-main">
          <div className="schedule-head">
            <code className="schedule-cron" data-testid="schedule-cron-text">
              {schedule.cron}
            </code>
            <ScheduleSourceBadge source={schedule.source} />
            <span className="muted" title={t("schedule.timezone")}>
              {timezoneLabel(schedule.timezone)}
            </span>
          </div>

          <div className="schedule-next" data-testid="schedule-upcoming">
            {enabled ? (
              schedule.upcoming.length > 0 ? (
                <>
                  <span className="preview-label">{t("schedule.upcoming")}</span>
                  <ol className="fire-list">
                    {schedule.upcoming.map((fire) => (
                      <li key={fire}>
                        <FireTime value={fire} now={now} />
                      </li>
                    ))}
                  </ol>
                </>
              ) : (
                <span className="muted">{t("common.empty")}</span>
              )
            ) : (
              <span className="muted">{t("schedule.disabledHint")}</span>
            )}
          </div>

          <dl className="schedule-facts">
            <div title={missedPolicyHint(schedule.missed_policy)}>
              <dt>{t("schedule.missed")}</dt>
              <dd data-testid="schedule-missed-text">
                {missedPolicyLabel(schedule.missed_policy)}
                {schedule.missed_policy === "run_all" && (
                  <span className="muted"> {t("schedule.maxCatchupShort", { count: schedule.max_catchup })}</span>
                )}
              </dd>
            </div>
            <div title={overlapPolicyHint(schedule.overlap_policy)}>
              <dt>{t("schedule.overlap")}</dt>
              <dd data-testid="schedule-overlap-text">{overlapPolicyLabel(schedule.overlap_policy)}</dd>
            </div>
            <div>
              <dt>{t("schedule.lastFire")}</dt>
              <dd>
                {schedule.last_fire_at ? <FireTime value={schedule.last_fire_at} now={now} /> : t("schedule.never")}
              </dd>
            </div>
            <div
              title={
                schedule.last_skipped_at
                  ? t("schedule.lastSkipped", { when: formatDateTime(schedule.last_skipped_at) })
                  : undefined
              }
            >
              <dt>{t("schedule.skipped")}</dt>
              <dd data-testid="schedule-skipped-count">{schedule.skipped_count}</dd>
            </div>
          </dl>

          {fromCode && <p className="schedule-note">{t("schedule.source.definition.note")}</p>}
        </div>

        <div className="schedule-actions">
          <label className="switch">
            <input
              type="checkbox"
              role="switch"
              checked={enabled}
              disabled={toggle.isPending}
              onChange={(e) => toggle.mutate({ id: schedule.id, patch: { enabled: e.target.checked } })}
              aria-label={t("schedule.toggleLabel", { cron: schedule.cron })}
              data-testid="schedule-toggle"
            />
            <span className="switch-track" aria-hidden="true" />
            <span className="switch-text">{enabled ? t("schedule.enabled") : t("schedule.disabled")}</span>
          </label>
          <div className="schedule-buttons">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={editing ? onCloseEdit : onEdit}
              aria-expanded={editing}
              data-testid="schedule-edit"
            >
              {t("schedule.edit")}
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm btn-danger-text"
              onClick={onDelete}
              data-testid="schedule-delete"
            >
              {t("schedule.delete")}
            </button>
          </div>
          {toggle.isError && (
            <span className="error-inline" role="alert">
              {describeError(toggle.error)}
            </span>
          )}
        </div>
      </div>

      {editing && (
        <ScheduleForm pipeline={pipeline} pipelineRef={pipelineRef} schedule={schedule} onDone={onCloseEdit} />
      )}
    </li>
  );
}

/** Seção "Agendamentos" do detalhe da pipeline (S2-01, S2-02). */
export function SchedulesCard({ pipeline, pipelineRef }: { pipeline: PipelineOut; pipelineRef: string }) {
  const schedules = useSchedules(pipeline.id);
  const remove = useDeleteSchedule(pipelineRef);
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<ScheduleOut | null>(null);
  // "hoje às…" / "amanhã às…" mudam com o relógio
  useNow(true, 30_000);
  const now = new Date();

  const items = [...(schedules.data ?? [])].sort((a, b) => {
    if (a.source !== b.source) return a.source === "definition" ? -1 : 1;
    return (a.created_at ?? "").localeCompare(b.created_at ?? "");
  });

  return (
    <Card
      title={t("schedule.title")}
      className="card-schedules"
      actions={
        !creating && (
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setCreating(true);
              setEditingId(null);
            }}
            data-testid="schedule-new"
          >
            {t("schedule.new")}
          </button>
        )
      }
    >
      <div data-testid="schedules">
        {creating && <ScheduleForm pipeline={pipeline} pipelineRef={pipelineRef} onDone={() => setCreating(false)} />}

        {schedules.isPending ? (
          <Loading />
        ) : schedules.isError ? (
          <ErrorBox error={schedules.error} onRetry={() => void schedules.refetch()} />
        ) : items.length === 0 ? (
          !creating && (
            <p className="muted" data-testid="schedules-empty">
              {t("schedule.empty")}
            </p>
          )
        ) : (
          <ul className="schedule-list" data-testid="schedule-list">
            {items.map((schedule) => (
              <ScheduleItem
                key={schedule.id}
                schedule={schedule}
                pipeline={pipeline}
                pipelineRef={pipelineRef}
                now={now}
                editing={editingId === schedule.id}
                onEdit={() => {
                  setEditingId(schedule.id);
                  setCreating(false);
                }}
                onCloseEdit={() => setEditingId(null)}
                onDelete={() => {
                  remove.reset();
                  setDeleting(schedule);
                }}
              />
            ))}
          </ul>
        )}
      </div>

      {deleting && (
        <ConfirmDialog
          title={t("schedule.deleteTitle")}
          confirmLabel={remove.isPending ? t("schedule.deleting") : t("schedule.deleteConfirm")}
          danger
          busy={remove.isPending}
          testId="schedule-delete-dialog"
          onDismiss={() => setDeleting(null)}
          onConfirm={() =>
            remove.mutate(deleting, {
              onSuccess: () => {
                if (editingId === deleting.id) setEditingId(null);
                setDeleting(null);
              },
            })
          }
        >
          <p>
            {t("schedule.deleteBody")} <code>{deleting.cron}</code>
          </p>
          {deleting.source === "definition" && <p>{t("schedule.deleteDefinitionBody")}</p>}
          {remove.isError && (
            <p className="error-inline" role="alert">
              {describeError(remove.error)}
            </p>
          )}
        </ConfirmDialog>
      )}
    </Card>
  );
}
