"""Pruebas HTTP de guardado progresivo y reanudación de encuesta (SCRUM-16)."""

from collections.abc import Generator
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.core.auth_deps import get_current_user
from src.core.exceptions import InvalidStateError, NotFoundError, ValidationError
from src.main import app
from src.survey.schemas import Answer
from src.survey.service import get_survey_manager
from tests.doubles.survey_doubles import (
    StubSurveyManager,
    build_catalog,
    build_survey,
)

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


def test_save_answer_when_valid_payload_then_returns_204_empty_body(
    api: TestClient, stub_manager: StubSurveyManager
) -> None:
    # Arrange
    survey_id = uuid4()

    # Act
    response = api.put(
        f"/api/surveys/{survey_id}/answers",
        json={"questionId": 1, "selectedOption": 2},
    )

    # Assert (CT-06 §1.A: 204 No Content sin cuerpo)
    assert response.status_code == 204
    assert response.content == b""
    assert stub_manager.calls == ["save_answer"]
    assert len(stub_manager.saved_payloads) == 1
    assert stub_manager.saved_payloads[0].question_id == 1
    assert stub_manager.saved_payloads[0].selected_option == 2


def test_save_answer_when_unauthenticated_then_returns_401(
    stub_manager: StubSurveyManager,
) -> None:
    # Arrange (sin override de get_current_user)
    app.dependency_overrides[get_survey_manager] = lambda: stub_manager
    try:
        with TestClient(app) as client:
            response = client.put(
                f"/api/surveys/{uuid4()}/answers",
                json={"questionId": 1, "selectedOption": 1},
            )
    finally:
        app.dependency_overrides.clear()

    # Assert (CT-06 §2: 401 sin invocar servicio)
    assert response.status_code == 401
    assert stub_manager.calls == []


@pytest.mark.parametrize(
    ("domain_error", "expected_status", "expected_detail"),
    [
        (NotFoundError("Encuesta no encontrada"), 404, "Encuesta no encontrada"),
        (
            InvalidStateError(
                "La encuesta ya fue completada y no admite modificaciones"
            ),
            409,
            "La encuesta ya fue completada y no admite modificaciones",
        ),
        (
            ValidationError("Pregunta u opción inválida"),
            422,
            "Pregunta u opción inválida",
        ),
    ],
)
def test_save_answer_when_domain_error_then_maps_to_expected_http_status(
    api: TestClient,
    stub_manager: StubSurveyManager,
    domain_error: Exception,
    expected_status: int,
    expected_detail: str,
) -> None:
    # Arrange
    stub_manager.error = domain_error

    # Act
    response = api.put(
        f"/api/surveys/{uuid4()}/answers",
        json={"questionId": 1, "selectedOption": 1},
    )

    # Assert (CT-06 §2)
    assert response.status_code == expected_status
    assert response.json() == {"detail": expected_detail}


@pytest.mark.parametrize(
    "invalid_body",
    [
        {"questionId": 1},
        {"questionId": 0, "selectedOption": 1},
        {"questionId": 1, "selectedOption": 0},
        {"questionId": 1, "selectedOption": 1, "optionValue": 99},
        {"questionId": 1, "selectedOption": 1, "userId": str(uuid4())},
    ],
)
def test_save_answer_when_malformed_body_then_returns_422_without_calling_service(
    api: TestClient,
    stub_manager: StubSurveyManager,
    invalid_body: dict[str, object],
) -> None:
    # Act
    response = api.put(
        f"/api/surveys/{uuid4()}/answers",
        json=invalid_body,
    )

    # Assert (CT-06 §3 y §4: extra='forbid' y mínimos >= 1 rechazan antes del servicio)
    assert response.status_code == 422
    assert stub_manager.calls == []


def test_start_survey_when_resuming_draft_then_returns_saved_answers_without_value(
    api: TestClient, stub_manager: StubSurveyManager
) -> None:
    # Arrange (CT-01 reanudación con respuestas previas persistidas)
    base_catalog = build_catalog(size=2)
    shuffled_questions = [
        base_catalog[1].model_copy(
            update={"options": list(reversed(base_catalog[1].options))}
        ),
        base_catalog[0].model_copy(
            update={"options": list(reversed(base_catalog[0].options))}
        ),
    ]
    existing_draft = build_survey(
        user_id=USER_ID,
        questions=shuffled_questions,
        answers=[
            Answer(question_id=1, selected_option=2, option_value=Decimal("20.00"))
        ],
    )
    stub_manager.draft = existing_draft

    # Act
    response = api.post("/api/surveys")

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["surveyId"] == str(existing_draft.survey_id)
    assert body["status"] == "DRAFT"
    assert [q["displayOrder"] for q in body["questions"]] == [1, 2]
    assert [o["selectedOption"] for o in body["questions"][0]["options"]] == [1, 2]
    assert body["answers"] == [{"questionId": 1, "selectedOption": 2}]
    assert "optionValue" not in body["answers"][0]
    assert stub_manager.calls == ["start_survey"]
