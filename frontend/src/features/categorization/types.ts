import { EvaluationResultResponse, EvaluationStatus, FinancialCategory } from "../survey/types";

export interface CategoryPresentation {
  title: string;
  description: string;
  badgeTone: "conservative" | "moderate" | "aggressive" | "provisional";
  planHighlights: string[];
}

/** Indica si el resultado de evaluación corresponde al estado provisional (BR-06). */
export function isProvisionalEvaluation(result: EvaluationResultResponse): boolean {
  return (
    result.evaluationStatus === EvaluationStatus.ERROR ||
    result.assignedCategory === FinancialCategory.UNDER_EVALUATION
  );
}

export const CATEGORY_PRESENTATIONS: Readonly<Record<FinancialCategory, CategoryPresentation>> = {
  [FinancialCategory.CONSERVATIVE]: {
    title: "Perfil Conservador",
    description:
      "Priorizas la estabilidad de tu capital y un fondo sólido antes de asumir riesgos.",
    badgeTone: "conservative",
    planHighlights: [
      "Meta inicial: fondo de liquidez equivalente a 3 a 6 meses de gastos.",
      "Instrumentos sugeridos: cuentas remuneradas y renta fija de bajo riesgo.",
    ],
  },
  [FinancialCategory.MODERATE]: {
    title: "Perfil Moderado",
    description:
      "Buscas un equilibrio entre protección financiera y crecimiento gradual a mediano plazo.",
    badgeTone: "moderate",
    planHighlights: [
      "Meta inicial: balance entre ahorro programado y diversificación controlada.",
      "Instrumentos sugeridos: combinación de renta fija y fondos diversificados.",
    ],
  },
  [FinancialCategory.AGGRESSIVE]: {
    title: "Perfil Crecimiento",
    description:
      "Tienes margen financiero y horizonte largo para buscar mayor rendimiento con volatilidad.",
    badgeTone: "aggressive",
    planHighlights: [
      "Meta inicial: maximizar aportes periódicos con horizonte de largo plazo.",
      "Instrumentos sugeridos: portafolio diversificado orientado a renta variable.",
    ],
  },
  [FinancialCategory.UNDER_EVALUATION]: {
    title: "En evaluación (Provisional)",
    description:
      "Tu encuesta se guardó, pero ocurrió una falla temporal al evaluarla. Tienes una " +
      "categoría provisional y puedes continuar.",
    badgeTone: "provisional",
    planHighlights: [
      "Tus respuestas quedaron guardadas de forma segura y la encuesta fue cerrada.",
      "Se asignó la categoría provisional (UNDER_EVALUATION) para continuar sin bloqueos.",
      "Cuando desees obtener tu categoría definitiva, puedes realizar una nueva evaluación.",
    ],
  },
};
