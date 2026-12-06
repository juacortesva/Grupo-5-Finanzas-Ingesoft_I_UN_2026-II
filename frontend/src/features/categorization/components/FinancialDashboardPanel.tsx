import { formatDecimalScore } from "../../../shared/utils/formatters";
import { EvaluationResultResponse } from "../../survey/types";
import { CATEGORY_PRESENTATIONS } from "../types";

interface FinancialDashboardPanelProps {
  result: EvaluationResultResponse;
  onReevaluate: () => void;
}

/** Panel principal con el resumen del perfil financiero asignado y su plan inicial. */
export function FinancialDashboardPanel({ result, onReevaluate }: FinancialDashboardPanelProps) {
  const presentation = CATEGORY_PRESENTATIONS[result.assignedCategory];

  return (
    <section className="dashboard-panel" aria-live="polite">
      <div className="dashboard-header">
        <p className="dashboard-kicker">Panel financiero inicial</p>
        <span className={`category-badge category-badge--${presentation.badgeTone}`}>
          {presentation.title}
        </span>
      </div>

      <p className="category-description">{presentation.description}</p>

      {result.totalScore !== null && (
        <p className="category-score">
          Puntaje ponderado: <strong>{formatDecimalScore(result.totalScore)}</strong>
        </p>
      )}

      <div className="dashboard-plan-section">
        <h2 className="dashboard-subtitle">Lineamientos del plan recomendado</h2>
        <ul className="plan-highlights">
          {presentation.planHighlights.map((highlight) => (
            <li key={highlight}>{highlight}</li>
          ))}
        </ul>
      </div>

      <div className="dashboard-actions">
        <button type="button" className="secondary-button" onClick={onReevaluate}>
          Volver a evaluar perfil
        </button>
      </div>
    </section>
  );
}
