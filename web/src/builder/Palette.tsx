import { useActionTypes } from "../api/queries";
import type { ActionType } from "../api/types";
import { pluginType } from "../graph/pluginTypes";
import { hasKey, t, typeLabel } from "../i18n";
import { taskTypeStyle } from "../graph/taskTypes";
import { BlockIcon } from "./BlockIcon";
import { PALETTE_TYPES } from "./model";

function describe(type: ActionType): string {
  const key = `builder.palette.desc.${type}`;
  if (hasKey(key)) return t(key);
  const plugin = pluginType(type);
  return plugin
    ? [plugin.description, t("builder.palette.pluginHint", { plugin: plugin.plugin })].filter(Boolean).join(" · ")
    : "";
}

function PaletteItem({
  type,
  onAdd,
  disabled,
}: {
  type: ActionType;
  onAdd: (type: ActionType) => void;
  disabled: boolean;
}) {
  const style = taskTypeStyle(type);
  return (
    <li>
      <button
        type="button"
        className="palette-item"
        disabled={disabled}
        data-testid={`palette-${type}`}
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
        </span>
      </button>
    </li>
  );
}

/**
 * Paleta de tipos de ação (S3-01): ícone, cor e descrição; clicar ou Enter adiciona o bloco.
 * A lista vem do servidor (`GET /action-types`, DoR-8): os do núcleo na ordem da paleta e os de plugin depois.
 */
export function Palette({ onAdd, disabled }: { onAdd: (type: ActionType) => void; disabled: boolean }) {
  const types = useActionTypes();
  const served = new Set((types.data ?? []).map((tp) => tp.name));
  const core = types.data ? PALETTE_TYPES.filter((type) => served.has(type)) : PALETTE_TYPES;
  const plugins = (types.data ?? []).filter((tp) => tp.plugin).map((tp) => tp.name);
  return (
    <nav className="palette" aria-label={t("builder.palette.title")} data-testid="palette">
      <div className="palette-head">
        <h3>{t("builder.palette.title")}</h3>
        <p className="muted small">{t("builder.palette.hint")}</p>
      </div>
      <ul>
        {core.map((type) => (
          <PaletteItem key={type} type={type} onAdd={onAdd} disabled={disabled} />
        ))}
      </ul>
      {plugins.length > 0 && (
        <>
          <h4 className="palette-subtitle">{t("builder.palette.plugins")}</h4>
          <ul data-testid="palette-plugins">
            {plugins.map((type) => (
              <PaletteItem key={type} type={type} onAdd={onAdd} disabled={disabled} />
            ))}
          </ul>
        </>
      )}
    </nav>
  );
}
