import { useCallback, useMemo } from "react";
import { SurveyApiPort, surveyApi } from "../api/surveyApi";
import { EvaluationResultResponse, QuestionDto, SurveyDraftResponse } from "../types";
import { useAnswerSaver } from "./useAnswerSaver";
import { SaveSyncState, useSurveyFeedback } from "./useSurveyFeedback";
import { useSurveyLoader } from "./useSurveyLoader";
import { useSurveyNavigation } from "./useSurveyNavigation";
import { useSurveySubmission } from "./useSurveySubmission";

export interface UseSurveyState {
  draft: SurveyDraftResponse | null;
  sortedQuestions: QuestionDto[];
  currentIndex: number;
  currentQuestion: QuestionDto | null;
  selectedOptionByQuestion: Readonly<Record<number, number>>;
  resumedAnswersCount: number;
  isLoading: boolean;
  isSavingAnswer: boolean;
  isSubmitting: boolean;
  isSubmissionBlocked: boolean;
  saveSyncState: SaveSyncState;
  errorMessage: string | null;
  result: EvaluationResultResponse | null;
  allRequiredAnswered: boolean;
  pendingRequiredCount: number;
  selectOption: (questionId: number, selectedOption: number) => Promise<void>;
  goToPreviousQuestion: () => void;
  goToNextQuestion: () => void;
  goToQuestion: (index: number) => void;
  goToFirstPendingQuestion: () => void;
  submitSurvey: () => Promise<void>;
  restartSurvey: () => Promise<void>;
  retryLoad: () => Promise<void>;
}

function countPendingRequired(
  questions: QuestionDto[],
  answers: Readonly<Record<number, number>>,
): number {
  return questions.filter((q) => q.isRequired && answers[q.questionId] === undefined).length;
}

function findFirstPendingIndex(
  questions: QuestionDto[],
  answers: Readonly<Record<number, number>>,
): number {
  const index = questions.findIndex((q) => q.isRequired && answers[q.questionId] === undefined);
  return index >= 0 ? index : 0;
}

/** Custom hook que orquesta el ciclo de vida de la encuesta (CT-01, CT-06 y CT-09). */
export function useSurvey(api: SurveyApiPort = surveyApi): UseSurveyState {
  const feedback = useSurveyFeedback();
  const loader = useSurveyLoader(api, feedback);
  const saver = useAnswerSaver(api, loader, feedback);
  const navigation = useSurveyNavigation(loader, feedback);
  const submission = useSurveySubmission(api, loader.view.draft, feedback);
  const { sortedQuestions, currentIndex, selectedOptionByQuestion } = loader.view;
  const { loadSurvey, setCurrentIndex } = loader;
  const { setSaveSyncState } = feedback;
  const { resetResult } = submission;

  const pendingRequiredCount = useMemo(
    () => countPendingRequired(sortedQuestions, selectedOptionByQuestion),
    [sortedQuestions, selectedOptionByQuestion],
  );
  const allRequiredAnswered = sortedQuestions.length > 0 && pendingRequiredCount === 0;

  const goToFirstPendingQuestion = useCallback(() => {
    setCurrentIndex(findFirstPendingIndex(sortedQuestions, selectedOptionByQuestion));
    setSaveSyncState("idle");
  }, [sortedQuestions, selectedOptionByQuestion, setCurrentIndex, setSaveSyncState]);

  const restartSurvey = useCallback(async () => {
    resetResult();
    await loadSurvey();
  }, [loadSurvey, resetResult]);

  return {
    ...loader.view,
    ...saver,
    ...navigation,
    currentQuestion: sortedQuestions[currentIndex] ?? null,
    errorMessage: feedback.errorMessage,
    saveSyncState: feedback.saveSyncState,
    isSubmitting: submission.isSubmitting,
    isSubmissionBlocked: submission.isSubmissionBlocked,
    result: submission.result,
    submitSurvey: submission.submitSurvey,
    allRequiredAnswered,
    pendingRequiredCount,
    goToFirstPendingQuestion,
    restartSurvey,
    retryLoad: loadSurvey,
  };
}
