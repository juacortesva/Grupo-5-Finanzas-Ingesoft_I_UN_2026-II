"""Pruebas HTTP del resultado provisional y fallos de cierre (SCRUM-20, CT-09 §1.A)."""

from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.categorization.enums import FinancialCategory
from src.core.auth_deps import get_current_user
from src.core.exceptions import (
    EvaluationPersistenceError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from src.main import app
from src.survey.service import get_survey_manager
from tests.doubles.survey_doubles import StubSurveyManager

USER_ID = uuid4()


@pytest.fixture()
def stub_manager() -> StubSurveyManager:
    return StubSurveyManager()


@pytest.fixture()
def api(stub_manager: StubSurveyManager) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_survey_manager] = lambda: stub_manager
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_complete_survey_when_provisional_evaluation_then_returns_200_under_evaluation(
    api: TestClient, stub_manager: StubSurveyManager
) -> None:
    # Arrange (BR-06 y CT-09 §1.A: respaldo provisional devuelve 200)
    survey_id = uuid4()
    stub_manager.result_category = FinancialCategory.UNDER_EVALUATION

    # Act
    response = api.post(f"/api/surveys/{survey_id}/complete")

    # Assert (coherencia BR-06: ERROR <-> UNDER_EVALUATION <-> totalScore null)
    assert response.status_code == 200
    assert response.json() == {
        "surveyId": str(survey_id),
        "assignedCategory": "UNDER_EVALUATION",
        "evaluationStatus": "ERROR",
        "totalScore": None,
    }
    assert stub_manager.calls == ["complete_survey"]


def test_complete_survey_when_unauthenticated_then_returns_401(
    stub_manager: StubSurveyManager,
) -> None:
    # Arrange (sin override de get_current_user)
    app.dependency_overrides[get_survey_manager] = lambda: stub_manager
    try:
        with TestClient(app) as client:
            response = client.post(f"/api/surveys/{uuid4()}/complete")
    finally:
        app.dependency_overrides.clear()

    # Assert (CT-09 §2: 401 sin invocar servicio)
    assert response.status_code == 401
    assert stub_manager.calls == []


@pytest.mark.parametrize(
    ("domain_error", "expected_status", "expected_detail"),
    [
        (NotFoundError("Encuesta no encontrada"), 404, "Encuesta no encontrada"),
        (
            InvalidStateError("La encuesta ya fue completada"),
            409,
            "La encuesta ya fue completada",
        ),
        (
            ValidationError("Faltan respuestas obligatorias"),
            422,
            "Faltan respuestas obligatorias",
        ),
        (
            EvaluationPersistenceError("No fue posible completar la evaluación"),
            503,
            "No fue posible completar la evaluación",
        ),
    ],
)
def test_complete_survey_when_domain_error_then_maps_to_expected_http_status(
    api: TestClient,
    stub_manager: StubSurveyManager,
    domain_error: Exception,
    expected_status: int,
    expected_detail: str,
) -> None:
    # Arrange
    stub_manager.error = domain_error

    # Act
    response = api.post(f"/api/surveys/{uuid4()}/complete")

    # Assert (CT-09 §2: mapeo 404, 409, 422 y 503 en fallo doble)
    assert response.status_code == expected_status
    assert response.json() == {"detail": expected_detail}
