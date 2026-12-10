import { useCallback, useState } from "react";
import { ApiError } from "../../../api/httpClient";
import { SurveyApiPort } from "../api/surveyApi";
import { EvaluationResultResponse, SurveyDraftResponse } from "../types";
import { SurveyFeedback } from "./useSurveyFeedback";

export interface SurveySubmission {
  isSubmitting: boolean;
  isSubmissionBlocked: boolean;
  result: EvaluationResultResponse | null;
  submitSurvey: () => Promise<void>;
  resetResult: () => void;
}

/** Completa la encuesta (CT-09) y conserva el resultado de la evaluación. */
export function useSurveySubmission(
  api: SurveyApiPort,
  draft: SurveyDraftResponse | null,
  feedback: SurveyFeedback,
): SurveySubmission {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSubmissionBlocked, setIsSubmissionBlocked] = useState(false);
  const [result, setResult] = useState<EvaluationResultResponse | null>(null);
  const { clearError, showError } = feedback;

  const submitSurvey = useCallback(async () => {
    if (!draft || isSubmissionBlocked) {
      return;
    }
    setIsSubmitting(true);
    clearError();
    try {
      setResult(await api.completeSurvey(draft.surveyId));
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 503) {
        setIsSubmissionBlocked(true);
      }
      showError(error);
    } finally {
      setIsSubmitting(false);
    }
  }, [api, draft, isSubmissionBlocked, clearError, showError]);

  const resetResult = useCallback(() => {
    setResult(null);
    setIsSubmissionBlocked(false);
  }, []);

  return { isSubmitting, isSubmissionBlocked, result, submitSurvey, resetResult };
}
