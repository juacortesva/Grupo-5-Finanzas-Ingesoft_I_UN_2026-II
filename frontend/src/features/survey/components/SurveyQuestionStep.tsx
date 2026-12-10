import { UseSurveyState } from "../hooks/useSurvey";
import { SaveSyncState } from "../hooks/useSurveyFeedback";
import { QuestionDto } from "../types";
import { QuestionCard } from "./QuestionCard";
import { SurveyNavigation } from "./SurveyNavigation";
import { SurveyProgressBar } from "./SurveyProgressBar";

interface SurveyQuestionStepProps {
  survey: UseSurveyState;
  question: QuestionDto;
}

const SAVE_STATUS_LABELS: Readonly<Record<Exclude<SaveSyncState, "idle">, string>> = {
  saving: "Guardando respuesta...",
  saved: "Guardado en tu borrador",
  error: "No se pudo guardar el cambio",
};

function SaveStatusPill({ state }: { state: Exclude<SaveSyncState, "idle"> }) {
  return (
    <span className={`save-status-pill save-status-pill--${state}`} role="status">
      {SAVE_STATUS_LABELS[state]}
    </span>
  );
}

/** Paso de la encuesta: reanudación, progreso, pregunta actual, guardado y navegación. */
export function SurveyQuestionStep({ survey, question }: SurveyQuestionStepProps) {
  const { sortedQuestions, currentIndex, selectedOptionByQuestion } = survey;

  return (
    <>
      {survey.resumedAnswersCount > 0 && (
        <div className="resume-banner" role="status">
          Borrador recuperado: conservamos tus {survey.resumedAnswersCount} respuesta(s)
          anterior(es) y continuamos en tu siguiente pregunta pendiente.
        </div>
      )}
      <SurveyProgressBar
        currentStep={currentIndex + 1}
        totalSteps={sortedQuestions.length}
        answeredCount={Object.keys(selectedOptionByQuestion).length}
        questions={sortedQuestions}
        selectedOptionByQuestion={selectedOptionByQuestion}
        onSelectStep={survey.goToQuestion}
      />
      <QuestionCard
        question={question}
        selectedOption={selectedOptionByQuestion[question.questionId]}
        isSaving={survey.isSavingAnswer || survey.isSubmitting}
        onSelectOption={(questionId, option) => void survey.selectOption(questionId, option)}
      />
      {survey.saveSyncState !== "idle" && (
        <div className="save-status-row">
          <SaveStatusPill state={survey.saveSyncState} />
        </div>
      )}
      <SurveyNavigation survey={survey} />
    </>
  );
}
