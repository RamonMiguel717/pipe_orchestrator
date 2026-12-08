import type { ActionType } from "../api/types";
import { hasKey, t, typeLabel } from "../i18n";
import { taskTypeStyle } from "../graph/taskTypes";
import { BlockIcon } from "./BlockIcon";
import { PALETTE_TYPES, SPRINT4_TYPES } from "./model";

function describe(type: ActionType): string {
  const key = `builder.palette.desc.${type}`;
  return hasKey(key) ? t(key) : "";
}

/** Paleta de tipos de ação (S3-01): ícone, cor e descrição; clicar ou Enter adiciona o bloco. */
export function Palette({ onAdd, disabled }: { onAdd: (type: ActionType) => void; disabled: boolean }) {
  return (
    <nav className="palette" aria-label={t("builder.palette.title")} data-testid="palette">
      <div className="palette-head">
        <h3>{t("builder.palette.title")}</h3>
        <p className="muted small">{t("builder.palette.hint")}</p>
      </div>
      <ul>
        {PALETTE_TYPES.map((type) => {
          const style = taskTypeStyle(type);
          const later = SPRINT4_TYPES.has(type);
          return (
            <li key={type}>
              <button
                type="button"
                className="palette-item"
                disabled={disabled}
                data-testid={`palette-${type}`}
                data-sprint4={later ? "true" : undefined}
                aria-label={t("builder.palette.add", { type: typeLabel(type) })}
                title={describe(type)}
                style={{ borderLeftColor: style.accent }}
                onClick={() => onAdd(type)}
              >
                <span className="block-node-icon" style={{ background: style.accent }}>
                  <BlockIcon type={type} size={14} />
                </span>
                <span className="palette-text">
                  <b>{typeLabel(type)}</b>
                  {later && (
                    <small className="palette-warn" title={t("builder.palette.sprint4Hint")}>
                      {t("builder.palette.sprint4")}
                    </small>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
