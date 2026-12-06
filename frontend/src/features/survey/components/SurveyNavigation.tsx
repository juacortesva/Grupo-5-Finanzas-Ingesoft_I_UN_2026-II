import { UseSurveyState } from "../hooks/useSurvey";

interface SurveyNavigationProps {
  survey: UseSurveyState;
}

interface PrimaryAction {
  label: string;
  disabled: boolean;
  onClick: () => void;
}

function resolvePrimaryAction(survey: UseSurveyState): PrimaryAction {
  const isLastQuestion = survey.currentIndex >= survey.sortedQuestions.length - 1;
  if (!isLastQuestion) {
    return {
      label: "Siguiente",
      disabled: survey.isSubmitting,
      onClick: survey.goToNextQuestion,
    };
  }
  return {
    label: survey.isSubmitting ? "Evaluando perfil..." : "Confirmar y enviar",
    disabled: !survey.allRequiredAnswered || survey.isSavingAnswer || survey.isSubmitting,
    onClick: () => void survey.submitSurvey(),
  };
}

/** Botones Anterior y Siguiente / Confirmar y enviar de la encuesta. */
export function SurveyNavigation({ survey }: SurveyNavigationProps) {
  const primaryAction = resolvePrimaryAction(survey);
  const isLastQuestion = survey.currentIndex >= survey.sortedQuestions.length - 1;
  const showPendingNotice = isLastQuestion && !survey.allRequiredAnswered && !survey.isSubmitting;

  return (
    <>
      {showPendingNotice && (
        <div className="pending-required-notice" role="status">
          <span>
            Te falta(n) {survey.pendingRequiredCount} pregunta(s) obligatoria(s) por responder.
          </span>
          <button
            type="button"
            className="secondary-button"
            onClick={survey.goToFirstPendingQuestion}
          >
            Ir a pregunta pendiente
          </button>
        </div>
      )}
      <div className="survey-navigation">
        <button
          type="button"
          className="secondary-button"
          disabled={survey.currentIndex === 0 || survey.isSubmitting}
          onClick={survey.goToPreviousQuestion}
        >
          Anterior
        </button>
        <button
          type="button"
          className="primary-button"
          disabled={primaryAction.disabled}
          onClick={primaryAction.onClick}
        >
          {primaryAction.label}
        </button>
      </div>
    </>
  );
}
