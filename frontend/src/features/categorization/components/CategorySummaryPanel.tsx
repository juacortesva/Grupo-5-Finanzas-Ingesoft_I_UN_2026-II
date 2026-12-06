import { formatDecimalScore } from "../../../shared/utils/formatters";
import { EvaluationResultResponse, EvaluationStatus, FinancialCategory } from "../../survey/types";
import { CATEGORY_PRESENTATIONS } from "../types";

interface CategorySummaryPanelProps {
  result: EvaluationResultResponse;
}

function ProvisionalStatusBox() {
  return (
    <div className="provisional-status-box" role="status">
      <p className="provisional-status-title">Resultado provisional activo</p>
      <p className="provisional-status-text">
        Tus respuestas ya quedaron registradas de forma definitiva. Puedes continuar al panel
        principal con lineamientos provisionales seguros.
      </p>
      <p className="result-meta">
        Puntaje definitivo: <strong>No disponible</strong>
      </p>
    </div>
  );
}

export function CategorySummaryPanel({ result }: CategorySummaryPanelProps) {
  const presentation = CATEGORY_PRESENTATIONS[result.assignedCategory];
  const isProvisional =
    result.evaluationStatus === EvaluationStatus.ERROR ||
    result.assignedCategory === FinancialCategory.UNDER_EVALUATION;

  return (
    <div className="category-summary">
      <span className={`category-badge category-badge--${presentation.badgeTone}`}>
        {presentation.title}
      </span>

      <p className="category-description">{presentation.description}</p>

      {isProvisional ? (
        <ProvisionalStatusBox />
      ) : (
        result.totalScore !== null && (
          <div className="result-meta">
            <span className="score-pill">
              Puntaje ponderado: <strong>{formatDecimalScore(result.totalScore)}</strong>
            </span>
          </div>
        )
      )}

      <ul className="plan-highlights">
        {presentation.planHighlights.map((highlight) => (
          <li key={highlight}>{highlight}</li>
        ))}
      </ul>
    </div>
  );
}
