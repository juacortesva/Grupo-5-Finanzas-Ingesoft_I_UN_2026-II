import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/httpClient";
import { mockSurveyApi, resetMockSurveyState } from "../api/mockSurveyApi";
import { SurveyView } from "./SurveyView";

describe("SurveyView", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetMockSurveyState();
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("test_survey_view_when_loaded_then_displays_question_and_saves_answer", async () => {
    // Arrange
    render(<SurveyView />);
    const firstOption = await screen.findByRole("radio", { name: "Más de 3 meses" });

    // Act
    fireEvent.click(firstOption);

    // Assert
    await waitFor(() => {
      expect(screen.getByText("Respuesta guardada en tu borrador.")).toBeInTheDocument();
    });
  });

  it("test_survey_view_when_all_questions_answered_then_completes_and_shows_category", async () => {
    // Arrange
    resetMockSurveyState({
      answers: [
        { questionId: 1, selectedOption: 2 },
        { questionId: 2, selectedOption: 2 },
        { questionId: 3, selectedOption: 2 },
        { questionId: 4, selectedOption: 2 },
      ],
    });
    render(<SurveyView />);
    const lastOption = await screen.findByRole("radio", {
      name: "Mantendría la inversión sin cambios",
    });

    // Act
    fireEvent.click(lastOption);
    const submitButton = await screen.findByRole("button", { name: "Confirmar y enviar" });
    await waitFor(() => expect(submitButton).not.toBeDisabled());
    fireEvent.click(submitButton);

    // Assert
    expect(await screen.findByText("¡Tu perfil financiero está listo!")).toBeInTheDocument();
    expect(screen.getByText("Perfil Moderado")).toBeInTheDocument();
  });

  it("test_survey_view_when_navigating_between_questions_then_updates_current_step", async () => {
    // Arrange
    render(<SurveyView />);
    expect(
      await screen.findByText(
        "¿Cuántos meses de gastos básicos cubre actualmente tu fondo de emergencia?",
      ),
    ).toBeInTheDocument();

    // Act
    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    expect(
      await screen.findByText(
        "¿Qué porcentaje de tus ingresos mensuales destinas al ahorro o inversión?",
      ),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Anterior" }));

    // Assert
    expect(
      await screen.findByText(
        "¿Cuántos meses de gastos básicos cubre actualmente tu fondo de emergencia?",
      ),
    ).toBeInTheDocument();
  });

  it(
    "test_survey_view_when_required_question_missing_on_last_step_" +
      "then_blocks_submit_and_jumps_to_pending",
    async () => {
      // Arrange
      resetMockSurveyState({
        answers: [
          { questionId: 2, selectedOption: 2 },
          { questionId: 3, selectedOption: 2 },
          { questionId: 4, selectedOption: 2 },
        ],
      });
      render(<SurveyView />);
      await screen.findByText(
        "¿Cuántos meses de gastos básicos cubre actualmente tu fondo de emergencia?",
      );

      // Act
      for (let step = 0; step < 4; step += 1) {
        fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
      }
      const submitButton = await screen.findByRole("button", { name: "Confirmar y enviar" });
      expect(submitButton).toBeDisabled();
      fireEvent.click(screen.getByRole("button", { name: "Ir a pregunta pendiente" }));

      // Assert
      expect(
        await screen.findByText(
          "¿Cuántos meses de gastos básicos cubre actualmente tu fondo de emergencia?",
        ),
      ).toBeInTheDocument();
    },
  );

  it("test_survey_view_when_initial_load_fails_then_shows_error_and_retries", async () => {
    // Arrange
    vi.spyOn(mockSurveyApi, "startSurvey").mockRejectedValueOnce(
      new ApiError(503, "Servicio temporalmente no disponible"),
    );
    render(<SurveyView />);
    const retryButton = await screen.findByRole("button", { name: "Reintentar" });
    expect(screen.getByRole("alert")).toBeInTheDocument();

    // Act
    fireEvent.click(retryButton);

    // Assert
    expect(
      await screen.findByText(
        "¿Cuántos meses de gastos básicos cubre actualmente tu fondo de emergencia?",
      ),
    ).toBeInTheDocument();
  });

  it("test_survey_view_when_completed_and_user_continues_then_shows_dashboard_panel", async () => {
    // Arrange
    resetMockSurveyState({
      answers: [
        { questionId: 1, selectedOption: 2 },
        { questionId: 2, selectedOption: 2 },
        { questionId: 3, selectedOption: 2 },
        { questionId: 4, selectedOption: 2 },
      ],
    });
    render(<SurveyView />);
    const lastOption = await screen.findByRole("radio", {
      name: "Mantendría la inversión sin cambios",
    });

    // Act
    fireEvent.click(lastOption);
    const submitButton = await screen.findByRole("button", { name: "Confirmar y enviar" });
    await waitFor(() => expect(submitButton).not.toBeDisabled());
    fireEvent.click(submitButton);
    const continueButton = await screen.findByRole("button", {
      name: "Continuar al panel principal",
    });
    fireEvent.click(continueButton);

    // Assert
    expect(await screen.findByText("Panel financiero inicial")).toBeInTheDocument();
    expect(screen.getByText("Perfil Moderado")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Volver a evaluar perfil" })).toBeInTheDocument();
  });
});
