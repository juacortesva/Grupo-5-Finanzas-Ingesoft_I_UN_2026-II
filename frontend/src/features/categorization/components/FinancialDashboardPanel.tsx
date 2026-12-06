import { formatDecimalScore } from "../../../shared/utils/formatters";
import { EvaluationResultResponse, EvaluationStatus, FinancialCategory } from "../../survey/types";
import { CATEGORY_PRESENTATIONS } from "../types";

interface FinancialDashboardPanelProps {
  result: EvaluationResultResponse;
  onReevaluate: () => void;
}

function DashboardProvisionalNotice() {
  return (
    <div className="provisional-status-box" role="status">
      <p className="provisional-status-title">Estado provisional preventivo</p>
      <p className="provisional-status-text">
        Los lineamientos mostrados son preventivos mientras se completa la evaluación definitiva. Si
        deseas realizar una nueva evaluación completa, usa el botón &quot;Volver a evaluar
        perfil&quot;.
      </p>
    </div>
  );
}

/** Panel principal con el resumen del perfil financiero asignado y su plan inicial. */
export function FinancialDashboardPanel({ result, onReevaluate }: FinancialDashboardPanelProps) {
  const presentation = CATEGORY_PRESENTATIONS[result.assignedCategory];
  const isProvisional =
    result.evaluationStatus === EvaluationStatus.ERROR ||
    result.assignedCategory === FinancialCategory.UNDER_EVALUATION;

  return (
    <section className="dashboard-panel" aria-live="polite">
      <div className="dashboard-header">
        <p className="dashboard-kicker">Panel financiero inicial</p>
        <span className={`category-badge category-badge--${presentation.badgeTone}`}>
          {presentation.title}
        </span>
      </div>

      <p className="category-description">{presentation.description}</p>

      {isProvisional ? (
        <DashboardProvisionalNotice />
      ) : (
        result.totalScore !== null && (
          <div className="result-meta">
            <span className="score-pill">
              Puntaje ponderado: <strong>{formatDecimalScore(result.totalScore)}</strong>
            </span>
          </div>
        )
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
