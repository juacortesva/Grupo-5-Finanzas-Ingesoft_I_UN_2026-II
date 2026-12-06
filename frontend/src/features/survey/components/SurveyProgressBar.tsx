import { QuestionDto } from "../types";

interface SurveyProgressBarProps {
  currentStep: number;
  totalSteps: number;
  answeredCount: number;
  questions?: QuestionDto[];
  selectedOptionByQuestion?: Readonly<Record<number, number>>;
  onSelectStep?: (index: number) => void;
}

interface StepPillsProps {
  questions: QuestionDto[];
  currentStep: number;
  selectedOptionByQuestion: Readonly<Record<number, number>>;
  onSelectStep?: (index: number) => void;
}

function StepPills({
  questions,
  currentStep,
  selectedOptionByQuestion,
  onSelectStep,
}: StepPillsProps) {
  return (
    <div className="step-pills" role="navigation" aria-label="Mapa de preguntas">
      {questions.map((question, index) => {
        const stepNumber = index + 1;
        const isCurrent = stepNumber === currentStep;
        const isAnswered = selectedOptionByQuestion[question.questionId] !== undefined;
        const stateClass = isCurrent
          ? "step-pill--current"
          : isAnswered
            ? "step-pill--answered"
            : "step-pill--pending";
        return (
          <button
            key={question.questionId}
            type="button"
            className={`step-pill ${stateClass}`}
            aria-label={`Ir a la pregunta ${stepNumber}`}
            aria-current={isCurrent ? "step" : undefined}
            onClick={() => onSelectStep?.(index)}
          >
            {stepNumber}
          </button>
        );
      })}
    </div>
  );
}

export function SurveyProgressBar({
  currentStep,
  totalSteps,
  answeredCount,
  questions = [],
  selectedOptionByQuestion = {},
  onSelectStep,
}: SurveyProgressBarProps) {
  const percentage = totalSteps > 0 ? Math.round((answeredCount / totalSteps) * 100) : 0;

  return (
    <div className="progress-container">
      <div className="progress-labels">
        <span>
          Pregunta {currentStep} de {totalSteps}
        </span>
        <span>
          {answeredCount} respondida(s) ({percentage}%)
        </span>
      </div>
      <div
        className="progress-track"
        role="progressbar"
        aria-valuenow={percentage}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="progress-fill" style={{ width: `${percentage}%` }} />
      </div>
      {questions.length > 0 && (
        <StepPills
          questions={questions}
          currentStep={currentStep}
          selectedOptionByQuestion={selectedOptionByQuestion}
          onSelectStep={onSelectStep}
        />
      )}
    </div>
  );
}
