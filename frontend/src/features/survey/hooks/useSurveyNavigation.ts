import { useCallback } from "react";
import { SurveyFeedback } from "./useSurveyFeedback";
import { SurveyLoader } from "./useSurveyLoader";

export interface SurveyNavigationActions {
  goToPreviousQuestion: () => void;
  goToNextQuestion: () => void;
  goToQuestion: (index: number) => void;
}

/** Avanza, retrocede o salta entre las preguntas del borrador. */
export function useSurveyNavigation(
  loader: SurveyLoader,
  feedback: SurveyFeedback,
): SurveyNavigationActions {
  const { setCurrentIndex } = loader;
  const questionCount = loader.view.sortedQuestions.length;
  const { setSaveSyncState } = feedback;

  const goToPreviousQuestion = useCallback(() => {
    setCurrentIndex((prev) => Math.max(0, prev - 1));
    setSaveSyncState("idle");
  }, [setCurrentIndex, setSaveSyncState]);

  const goToNextQuestion = useCallback(() => {
    setCurrentIndex((prev) => Math.min(questionCount - 1, prev + 1));
    setSaveSyncState("idle");
  }, [questionCount, setCurrentIndex, setSaveSyncState]);

  const goToQuestion = useCallback(
    (index: number) => {
      if (index < 0 || index >= questionCount) {
        return;
      }
      setCurrentIndex(index);
      setSaveSyncState("idle");
    },
    [questionCount, setCurrentIndex, setSaveSyncState],
  );

  return { goToPreviousQuestion, goToNextQuestion, goToQuestion };
}
