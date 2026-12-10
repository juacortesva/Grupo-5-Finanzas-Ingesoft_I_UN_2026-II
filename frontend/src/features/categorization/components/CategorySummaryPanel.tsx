import { EvaluationResultResponse } from "../../survey/types";
import { CATEGORY_PRESENTATIONS, isProvisionalEvaluation } from "../types";
import { EvaluationScoreBadge } from "./EvaluationScoreBadge";

interface CategorySummaryPanelProps {
  result: EvaluationResultResponse;
}

function ProvisionalStatusBox() {
  return (
    <div className="provisional-status-box" role="status">
      <p className="provisional-status-title">Resultado provisional por falla temporal</p>
      <p className="provisional-status-text">
        Ocurrió una falla temporal al evaluar tu encuesta, pero tus respuestas ya quedaron
        registradas de forma segura. Puedes continuar al panel principal o realizar una nueva
        evaluación cuando lo desees.
      </p>
      <p className="result-meta">
        Puntaje definitivo: <strong>No disponible</strong>
      </p>
    </div>
  );
}

export function CategorySummaryPanel({ result }: CategorySummaryPanelProps) {
  const presentation = CATEGORY_PRESENTATIONS[result.assignedCategory];
  const isProvisional = isProvisionalEvaluation(result);

  return (
    <div className="category-summary">
      <span className={`category-badge category-badge--${presentation.badgeTone}`}>
        {presentation.title}
      </span>

      <p className="category-description">{presentation.description}</p>

      {isProvisional ? (
        <ProvisionalStatusBox />
      ) : (
        <EvaluationScoreBadge totalScore={result.totalScore} />
      )}

      <ul className="plan-highlights">
        {presentation.planHighlights.map((highlight) => (
          <li key={highlight}>{highlight}</li>
        ))}
      </ul>
    </div>
  );
}
