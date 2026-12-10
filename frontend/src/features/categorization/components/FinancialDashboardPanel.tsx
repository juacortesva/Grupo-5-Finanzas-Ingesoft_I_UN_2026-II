import { EvaluationResultResponse } from "../../survey/types";
import { CATEGORY_PRESENTATIONS, isProvisionalEvaluation } from "../types";
import { EvaluationScoreBadge } from "./EvaluationScoreBadge";

interface FinancialDashboardPanelProps {
  result: EvaluationResultResponse;
  onReevaluate: () => void;
}

function DashboardProvisionalNotice() {
  return (
    <div className="provisional-status-box" role="status">
      <p className="provisional-status-title">Estado provisional por falla temporal</p>
      <p className="provisional-status-text">
        Tu encuesta quedó guardada con categoría provisional debido a una falla temporal en la
        evaluación. Cuando desees obtener tu categoría definitiva, usa el botón &quot;Volver a
        evaluar perfil&quot;.
      </p>
    </div>
  );
}

/** Panel principal con el resumen del perfil financiero asignado y su plan inicial. */
export function FinancialDashboardPanel({ result, onReevaluate }: FinancialDashboardPanelProps) {
  const presentation = CATEGORY_PRESENTATIONS[result.assignedCategory];
  const isProvisional = isProvisionalEvaluation(result);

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
        <EvaluationScoreBadge totalScore={result.totalScore} />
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
