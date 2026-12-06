import { CategorySummaryPanel } from "../../categorization/components/CategorySummaryPanel";
import { EvaluationResultResponse, EvaluationStatus, FinancialCategory } from "../types";

interface SurveyResultCardProps {
  result: EvaluationResultResponse;
  onContinue: () => void;
  onRestart: () => void;
}

export function SurveyResultCard({ result, onContinue, onRestart }: SurveyResultCardProps) {
  const isProvisional =
    result.evaluationStatus === EvaluationStatus.ERROR ||
    result.assignedCategory === FinancialCategory.UNDER_EVALUATION;

  return (
    <section className="result-card" aria-live="polite">
      <header className="result-header">
        <p className="dashboard-kicker">
          {isProvisional ? "Resultado provisional" : "Evaluación completada"}
        </p>
        <h2 className="result-title">
          {isProvisional
            ? "Encuesta completada con evaluación pendiente"
            : "¡Tu perfil financiero está listo!"}
        </h2>
      </header>

      <CategorySummaryPanel result={result} />

      <div className="result-actions">
        <button type="button" className="primary-button" onClick={onContinue}>
          Continuar al panel principal
        </button>
        <button type="button" className="secondary-button" onClick={onRestart}>
          Realizar nueva evaluación
        </button>
      </div>
    </section>
  );
}
