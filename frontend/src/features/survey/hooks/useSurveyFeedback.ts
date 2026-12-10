import { useCallback, useState } from "react";
import { ApiError } from "../../../api/httpClient";

export type SaveSyncState = "idle" | "saving" | "saved" | "error";

/** Mensajes visibles para el usuario, compartidos por los hooks de la encuesta. */
export interface SurveyFeedback {
  errorMessage: string | null;
  saveSyncState: SaveSyncState;
  showError: (error: unknown) => void;
  clearError: () => void;
  setSaveSyncState: (state: SaveSyncState) => void;
}

function resolveUserErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "Ocurrió un error inesperado. Por favor, intenta nuevamente.";
}

/** Estado del mensaje de error y de sincronización de guardado de la encuesta. */
export function useSurveyFeedback(): SurveyFeedback {
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [saveSyncState, setSaveSyncState] = useState<SaveSyncState>("idle");

  const showError = useCallback((error: unknown) => {
    setErrorMessage(resolveUserErrorMessage(error));
  }, []);

  const clearError = useCallback(() => {
    setErrorMessage(null);
  }, []);

  return {
    errorMessage,
    saveSyncState,
    showError,
    clearError,
    setSaveSyncState,
  };
}
