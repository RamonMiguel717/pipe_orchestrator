import { t, typeLabel } from "../i18n";
import { TASK_TYPES, TASK_TYPE_STYLES } from "./taskTypes";
import { DATA_STROKE, ORDER_DASH, ORDER_STROKE } from "./transform";

/** Legenda do grafo: arestas sólidas (dados) × tracejadas (ordem) e cores por tipo. */
export function GraphLegend() {
  return (
    <div className="legend" data-testid="graph-legend">
      <div className="legend-section">
        <span className="legend-title">{t("graph.legend.title")}</span>
        <span className="legend-item" data-testid="legend-data">
          <svg width="40" height="10" aria-hidden="true">
            <line x1="0" y1="5" x2="40" y2="5" stroke={DATA_STROKE} strokeWidth="2" />
          </svg>
          {t("graph.legend.data")}
        </span>
        <span className="legend-item" data-testid="legend-order">
          <svg width="40" height="10" aria-hidden="true">
            <line x1="0" y1="5" x2="40" y2="5" stroke={ORDER_STROKE} strokeWidth="2" strokeDasharray={ORDER_DASH} />
          </svg>
          {t("graph.legend.order")}
        </span>
      </div>
      <div className="legend-section">
        <span className="legend-title">{t("graph.legend.types")}</span>
        {TASK_TYPES.map((type) => (
          <span className="legend-type" key={type}>
            <span className="swatch" style={{ background: TASK_TYPE_STYLES[type].accent }} aria-hidden="true" />
            {typeLabel(type)}
          </span>
        ))}
      </div>
    </div>
  );
}
