import { Dispatch, SetStateAction, useCallback, useEffect, useMemo, useState } from "react";
import { findNextPendingQuestionIndex } from "../../../shared/utils/formatters";
import { SurveyApiPort } from "../api/surveyApi";
import { QuestionDto, SurveyDraftResponse, SurveyStatus } from "../types";
import { SurveyFeedback } from "./useSurveyFeedback";

/** Estado del borrador visible para la vista. */
export interface SurveyDraftView {
  draft: SurveyDraftResponse | null;
  sortedQuestions: QuestionDto[];
  currentIndex: number;
  selectedOptionByQuestion: Readonly<Record<number, number>>;
  resumedAnswersCount: number;
  isLoading: boolean;
}

export interface SurveyLoader {
  view: SurveyDraftView;
  setSelectedMap: Dispatch<SetStateAction<Record<number, number>>>;
  setCurrentIndex: Dispatch<SetStateAction<number>>;
  loadSurvey: () => Promise<void>;
}

function sortQuestions(questions: QuestionDto[]): QuestionDto[] {
  return [...questions].sort((a, b) => a.displayOrder - b.displayOrder);
}

function buildAnswerMap(draft: SurveyDraftResponse): Record<number, number> {
  const map: Record<number, number> = {};
  for (const answer of draft.answers) {
    map[answer.questionId] = answer.selectedOption;
  }
  return map;
}

/** Inicia o reanuda el borrador (CT-01) y mantiene las respuestas y la pregunta actual. */
export function useSurveyLoader(api: SurveyApiPort, feedback: SurveyFeedback): SurveyLoader {
  const [draft, setDraft] = useState<SurveyDraftResponse | null>(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [selectedOptionByQuestion, setSelectedMap] = useState<Record<number, number>>({});
  const [resumedAnswersCount, setResumedAnswersCount] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const { clearError, setSaveSyncState, showError } = feedback;

  const loadSurvey = useCallback(async () => {
    setIsLoading(true);
    clearError();
    setSaveSyncState("idle");
    setResumedAnswersCount(0);
    try {
      const loaded = await api.startSurvey();
      const isResumed = loaded.status === SurveyStatus.DRAFT && loaded.answers.length > 0;
      setDraft(loaded);
      setSelectedMap(buildAnswerMap(loaded));
      setResumedAnswersCount(isResumed ? loaded.answers.length : 0);
      setCurrentIndex(
        findNextPendingQuestionIndex(sortQuestions(loaded.questions), loaded.answers),
      );
    } catch (error: unknown) {
      showError(error);
    } finally {
      setIsLoading(false);
    }
  }, [api, clearError, setSaveSyncState, showError]);

  useEffect(() => {
    void loadSurvey();
  }, [loadSurvey]);

  const sortedQuestions = useMemo(() => (draft ? sortQuestions(draft.questions) : []), [draft]);
  const view = {
    draft,
    sortedQuestions,
    currentIndex,
    selectedOptionByQuestion,
    resumedAnswersCount,
    isLoading,
  };
  return { view, setSelectedMap, setCurrentIndex, loadSurvey };
}
