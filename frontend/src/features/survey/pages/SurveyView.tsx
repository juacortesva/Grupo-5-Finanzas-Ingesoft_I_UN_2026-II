import { useState } from "react";
import { ErrorAlert } from "../../../shared/components/ErrorAlert";
import { FinancialDashboardPanel } from "../../categorization/components/FinancialDashboardPanel";
import { SurveyQuestionStep } from "../components/SurveyQuestionStep";
import { SurveyResultCard } from "../components/SurveyResultCard";
import { useSurvey } from "../hooks/useSurvey";

export function SurveyView() {
  const survey = useSurvey();
  const [isDashboardOpen, setIsDashboardOpen] = useState(false);

  const handleRestart = () => {
    setIsDashboardOpen(false);
    void survey.restartSurvey();
  };

  if (survey.isLoading) {
    return (
      <section className="survey-card" aria-busy="true">
        <p className="status-text">Cargando tu cuestionario financiero...</p>
      </section>
    );
  }

  if (survey.result !== null) {
    return isDashboardOpen ? (
      <FinancialDashboardPanel result={survey.result} onReevaluate={handleRestart} />
    ) : (
      <SurveyResultCard
        result={survey.result}
        onContinue={() => setIsDashboardOpen(true)}
        onRestart={handleRestart}
      />
    );
  }

  if (survey.draft === null && survey.errorMessage !== null) {
    return (
      <section className="survey-card">
        <ErrorAlert message={survey.errorMessage} />
        <div className="retry-actions">
          <button type="button" className="primary-button" onClick={() => void survey.retryLoad()}>
            Reintentar
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="survey-card">
      {survey.errorMessage !== null && <ErrorAlert message={survey.errorMessage} />}
      {survey.currentQuestion !== null ? (
        <SurveyQuestionStep survey={survey} question={survey.currentQuestion} />
      ) : (
        <p className="status-text">No hay preguntas activas disponibles en este momento.</p>
      )}
    </section>
  );
}
