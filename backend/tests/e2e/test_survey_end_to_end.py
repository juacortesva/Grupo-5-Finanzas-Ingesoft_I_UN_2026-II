"""Pruebas de sistema de extremo a extremo y privacidad (SCRUM-22).

Verifican el flujo completo HTTP -> SurveyManager -> CategorizationService ->
Repositorios SQLAlchemy sin dobles en el camino feliz ni en privacidad:
- Inicio, guardado progresivo, reanudación idempotente, actualización de
  respuesta previa, cierre con evaluación exacta e inicio de un nuevo ciclo.
- Aislamiento estricto entre usuarios (404 en lectura/escritura/cierre ajeno) y
  ausencia total de pesos o valores internos en las respuestas HTTP.
- Rechazo de inyección de campos prohibidos (optionValue, userId) en el body.
- Tolerancia a fallos de evaluación (BR-06) devolviendo UNDER_EVALUATION sin
  perder respuestas ni filtrar trazas internas.
"""

from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.categorization.engine import ScoringEngine
from src.categorization.models import FinancialProfileModel
from src.core.config import settings
from src.survey.models import AnswerModel, SurveyModel

AUTH_USER_1 = {"Authorization": "Bearer dev-user-1"}
AUTH_USER_2 = {"Authorization": "Bearer dev-user-2"}


def _assert_no_internal_weights_leaked(payload: dict[str, object]) -> None:
    """Garantiza que ningún DTO expuesto filtre pesos o valores internos."""
    serialized = str(payload)
    assert "optionValue" not in serialized
    assert "option_value" not in serialized
    assert '"weight"' not in serialized
    assert "'weight'" not in serialized


def test_e2e_full_survey_lifecycle_resume_overwrite_and_restart(
    client: TestClient,
    db_session: Session,
) -> None:
    # 1. Inicio de encuesta (CT-01): catálogo ordenado y sin pesos
    started = client.post("/api/surveys", headers=AUTH_USER_1)
    assert started.status_code == 200
    start_body = started.json()
    _assert_no_internal_weights_leaked(start_body)

    survey_id = start_body["surveyId"]
    assert start_body["status"] == "DRAFT"
    assert start_body["answers"] == []
    assert [q["displayOrder"] for q in start_body["questions"]] == [1, 2]

    # 2. Guardado progresivo inicial de la pregunta 1 (opción 1 -> 15.00)
    save_q1_first = client.put(
        f"/api/surveys/{survey_id}/answers",
        headers=AUTH_USER_1,
        json={"questionId": 1, "selectedOption": 1},
    )
    assert save_q1_first.status_code == 204
    assert save_q1_first.content == b""

    # 3. Reanudación tras recarga (BR-02): recupera mismo draft con respuesta previa
    resumed = client.post("/api/surveys", headers=AUTH_USER_1)
    assert resumed.status_code == 200
    resumed_body = resumed.json()
    _assert_no_internal_weights_leaked(resumed_body)
    assert resumed_body["surveyId"] == survey_id
    assert resumed_body["status"] == "DRAFT"
    assert resumed_body["answers"] == [{"questionId": 1, "selectedOption": 1}]

    # 4. Actualiza pregunta 1 (45.00) y responde pregunta 2 (50.00)
    save_q1_updated = client.put(
        f"/api/surveys/{survey_id}/answers",
        headers=AUTH_USER_1,
        json={"questionId": 1, "selectedOption": 3},
    )
    save_q2 = client.put(
        f"/api/surveys/{survey_id}/answers",
        headers=AUTH_USER_1,
        json={"questionId": 2, "selectedOption": 3},
    )
    assert save_q1_updated.status_code == 204
    assert save_q2.status_code == 204

    # 5. Cierre y evaluación definitiva (45.00 + 50.00 = 95.00 -> AGGRESSIVE)
    completed = client.post(f"/api/surveys/{survey_id}/complete", headers=AUTH_USER_1)
    assert completed.status_code == 200
    result_body = completed.json()
    _assert_no_internal_weights_leaked(result_body)
    assert result_body["surveyId"] == survey_id
    assert result_body["evaluationStatus"] == "COMPLETED"
    assert result_body["assignedCategory"] == "AGGRESSIVE"
    assert result_body["totalScore"] == "95.00"

    # 6. Verificación en persistencia real de cierre y perfil financiero
    db_survey = db_session.execute(
        select(SurveyModel).where(SurveyModel.survey_id == UUID(survey_id))
    ).scalar_one()
    db_profile = db_session.execute(
        select(FinancialProfileModel).where(
            FinancialProfileModel.client_id == UUID(settings.dev_user_1_id)
        )
    ).scalar_one()
    assert db_survey.status == "COMPLETED"
    assert db_survey.completed_at is not None
    assert db_profile.assigned_category == "AGGRESSIVE"
    assert db_profile.total_score == Decimal("95.00")

    # 7. Inmutabilidad post-cierre (BR-03 -> 409 Conflict)
    assert (
        client.put(
            f"/api/surveys/{survey_id}/answers",
            headers=AUTH_USER_1,
            json={"questionId": 1, "selectedOption": 1},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/surveys/{survey_id}/complete",
            headers=AUTH_USER_1,
        ).status_code
        == 409
    )

    # 8. Un nuevo inicio tras completar crea un borrador distinto y limpio
    restarted = client.post("/api/surveys", headers=AUTH_USER_1)
    assert restarted.status_code == 200
    restarted_body = restarted.json()
    assert restarted_body["surveyId"] != survey_id
    assert restarted_body["status"] == "DRAFT"
    assert restarted_body["answers"] == []


def test_e2e_cross_user_privacy_isolation_returns_404_across_all_endpoints(
    client: TestClient,
) -> None:
    # Arrange: Usuario 1 inicia encuesta y guarda una respuesta
    user1_draft = client.post("/api/surveys", headers=AUTH_USER_1).json()
    user1_survey_id = user1_draft["surveyId"]
    assert (
        client.put(
            f"/api/surveys/{user1_survey_id}/answers",
            headers=AUTH_USER_1,
            json={"questionId": 1, "selectedOption": 2},
        ).status_code
        == 204
    )

    # Act: Usuario 2 intenta guardar respuestas o completar la encuesta de Usuario 1
    foreign_put = client.put(
        f"/api/surveys/{user1_survey_id}/answers",
        headers=AUTH_USER_2,
        json={"questionId": 2, "selectedOption": 1},
    )
    foreign_complete = client.post(
        f"/api/surveys/{user1_survey_id}/complete",
        headers=AUTH_USER_2,
    )
    user2_own_start = client.post("/api/surveys", headers=AUTH_USER_2)

    # Assert: 404 (nunca 403) para no filtrar existencia y aislamiento total del draft
    assert foreign_put.status_code == 404
    assert foreign_complete.status_code == 404
    assert user2_own_start.status_code == 200
    user2_body = user2_own_start.json()
    assert user2_body["surveyId"] != user1_survey_id
    assert user2_body["answers"] == []


@pytest.mark.parametrize(
    "tampered_payload",
    [
        {"questionId": 1, "selectedOption": 1, "optionValue": 999},
        {"questionId": 1, "selectedOption": 1, "userId": settings.dev_user_2_id},
        {"questionId": 1, "selectedOption": 1, "clientId": settings.dev_user_2_id},
    ],
)
def test_e2e_rejects_client_injected_score_or_identity_fields(
    client: TestClient,
    db_session: Session,
    tampered_payload: dict[str, object],
) -> None:
    # Arrange
    survey_id = client.post("/api/surveys", headers=AUTH_USER_1).json()["surveyId"]

    # Act
    response = client.put(
        f"/api/surveys/{survey_id}/answers",
        headers=AUTH_USER_1,
        json=tampered_payload,
    )

    # Assert: esquema estricto rechaza con 422 antes de tocar persistencia
    assert response.status_code == 422
    persisted_answers = db_session.execute(select(AnswerModel)).scalars().all()
    assert persisted_answers == []


def test_e2e_when_engine_fails_then_preserves_answers_and_returns_provisional(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange: completar respuestas válidas y simular fallo del motor de evaluación
    survey_id = client.post("/api/surveys", headers=AUTH_USER_1).json()["surveyId"]
    assert (
        client.put(
            f"/api/surveys/{survey_id}/answers",
            headers=AUTH_USER_1,
            json={"questionId": 1, "selectedOption": 2},
        ).status_code
        == 204
    )
    assert (
        client.put(
            f"/api/surveys/{survey_id}/answers",
            headers=AUTH_USER_1,
            json={"questionId": 2, "selectedOption": 2},
        ).status_code
        == 204
    )

    def _boom_calculate_score(
        self: ScoringEngine, answers: list[Decimal]
    ) -> Decimal:
        raise RuntimeError("Fallo interno simulado en el motor de puntaje")

    monkeypatch.setattr(ScoringEngine, "calculate_score", _boom_calculate_score)

    # Act
    response = client.post(f"/api/surveys/{survey_id}/complete", headers=AUTH_USER_1)

    # Assert (BR-06): cierre seguro y estado provisional UNDER_EVALUATION
    assert response.status_code == 200
    body = response.json()
    _assert_no_internal_weights_leaked(body)
    assert body["surveyId"] == survey_id
    assert body["evaluationStatus"] == "ERROR"
    assert body["assignedCategory"] == "UNDER_EVALUATION"
    assert body["totalScore"] is None
    assert "Fallo interno simulado" not in str(body)

    db_survey = db_session.execute(
        select(SurveyModel).where(SurveyModel.survey_id == UUID(survey_id))
    ).scalar_one()
    db_answers = db_session.execute(
        select(AnswerModel).where(AnswerModel.survey_id == UUID(survey_id))
    ).scalars().all()
    db_profile = db_session.execute(
        select(FinancialProfileModel).where(
            FinancialProfileModel.client_id == UUID(settings.dev_user_1_id)
        )
    ).scalar_one()

    assert db_survey.status == "COMPLETED"
    assert len(db_answers) == 2
    assert db_profile.assigned_category == "UNDER_EVALUATION"
    assert db_profile.evaluation_status == "ERROR"
    assert db_profile.total_score is None
