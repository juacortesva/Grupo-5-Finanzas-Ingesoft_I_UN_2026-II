import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetMockSurveyState } from "../api/mockSurveyApi";
import { SurveyResultCard } from "../components/SurveyResultCard";
import { EvaluationStatus, FinancialCategory } from "../types";
import { SurveyView } from "./SurveyView";

const FOUR_ANSWERED = [
  { questionId: 1, selectedOption: 2 },
  { questionId: 2, selectedOption: 2 },
  { questionId: 3, selectedOption: 2 },
  { questionId: 4, selectedOption: 2 },
];

async function answerLastQuestionAndSubmit() {
  const lastOption = await screen.findByRole("radio", {
    name: "Mantendría la inversión sin cambios",
  });
  fireEvent.click(lastOption);
  await screen.findByText("Guardado en tu borrador");
  const submitButton = await screen.findByRole("button", { name: "Confirmar y enviar" });
  await waitFor(() => expect(submitButton).not.toBeDisabled());
  fireEvent.click(submitButton);
}

describe("ProvisionalEvaluation", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetMockSurveyState();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it(
    "test_survey_view_when_evaluation_returns_error_" +
      "then_displays_provisional_under_evaluation_state",
    async () => {
      // Arrange
      resetMockSurveyState({ simulateEvaluationError: true, answers: FOUR_ANSWERED });
      render(<SurveyView />);

      // Act
      await answerLastQuestionAndSubmit();

      // Assert
      expect(
        await screen.findByText("Encuesta completada con evaluación pendiente"),
      ).toBeInTheDocument();
      expect(screen.getByText("En evaluación (Provisional)")).toBeInTheDocument();
      expect(screen.getByText(/ocurrió una falla temporal al evaluarla/i)).toBeInTheDocument();
      expect(screen.getByText("No disponible")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: "Continuar al panel principal" }));
      expect(await screen.findByText("Estado provisional por falla temporal")).toBeInTheDocument();
    },
  );

  it(
    "test_survey_view_when_complete_returns_503_" + "then_shows_error_and_disables_resubmit",
    async () => {
      // Arrange
      resetMockSurveyState({ simulateDoublePersistenceError: true, answers: FOUR_ANSWERED });
      render(<SurveyView />);

      // Act
      await answerLastQuestionAndSubmit();

      // Assert
      const expectedMsg =
        "No fue posible completar la evaluación en este momento. Intenta más tarde.";
      expect(await screen.findByText(expectedMsg)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Confirmar y enviar" })).toBeDisabled();
      expect(screen.getByRole("button", { name: "Realizar nueva evaluación" })).toBeInTheDocument();
    },
  );

  it(
    "test_survey_result_card_when_completed_successfully_" +
      "then_displays_formatted_decimal_score",
    () => {
      // Arrange
      const result = {
        surveyId: "00000000-0000-4000-8000-000000000101",
        assignedCategory: FinancialCategory.MODERATE,
        evaluationStatus: EvaluationStatus.COMPLETED,
        totalScore: "57.5",
      };

      // Act
      render(<SurveyResultCard result={result} onContinue={vi.fn()} onRestart={vi.fn()} />);

      // Assert
      expect(screen.getByText("57.50")).toBeInTheDocument();
      expect(
        screen.queryByText("Resultado provisional por falla temporal"),
      ).not.toBeInTheDocument();
    },
  );
});
