import { FinancialCategory } from "../survey/types";

export interface CategoryPresentation {
  title: string;
  description: string;
  badgeTone: "conservative" | "moderate" | "aggressive" | "provisional";
  planHighlights: string[];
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
    title: "Evaluación provisional en curso",
    description:
      "Tus respuestas quedaron guardadas de forma segura y la encuesta fue cerrada. El cálculo " +
      "definitivo de tu perfil está pendiente de procesamiento; mientras tanto aplicamos " +
      "lineamientos conservadores de resguardo.",
    badgeTone: "provisional",
    planHighlights: [
      "Tus respuestas permanecen registradas de forma definitiva; no necesitas repetir el proceso.",
      "Prioriza liquidez en instrumentos de bajo riesgo mientras se emite tu perfil definitivo.",
      "Evita comprometer capital en activos volátiles hasta confirmar tu categoría final.",
    ],
  },
};
