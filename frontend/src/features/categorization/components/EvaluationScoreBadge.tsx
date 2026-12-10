import { formatDecimalScore } from "../../../shared/utils/formatters";

interface EvaluationScoreBadgeProps {
  totalScore: string | null;
}

/** Muestra el puntaje ponderado formateado cuando la evaluación fue completada. */
export function EvaluationScoreBadge({ totalScore }: EvaluationScoreBadgeProps) {
  if (totalScore === null) {
    return null;
  }

  return (
    <div className="result-meta">
      <span className="score-pill">
        Puntaje ponderado: <strong>{formatDecimalScore(totalScore)}</strong>
      </span>
    </div>
  );
}
