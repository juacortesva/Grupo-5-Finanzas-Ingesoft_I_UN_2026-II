"""Integración SCRUM-18: perfil financiero definitivo y provisional (CT-12).

Verifica `SqlAlchemyProfileRepository` contra PostgreSQL: upsert de un perfil
por cliente (BR-04), respaldo provisional coherente con BR-06 y rollback ante
fallos para que el guardado provisional funcione en la misma sesión (CT-10).
"""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.categorization.enums import EvaluationStatus, FinancialCategory
from src.categorization.models import FinancialProfileModel
from src.categorization.repository import SqlAlchemyProfileRepository
from src.categorization.schemas import ProfileEvaluation
from src.core.config import settings
from src.survey.models import SurveyModel

pytestmark = pytest.mark.integration

CLIENT_ID = UUID(settings.dev_user_1_id)
OTHER_CLIENT_ID = UUID(settings.dev_user_2_id)


def _completed_survey(session: Session, client_id: UUID = CLIENT_ID) -> UUID:
    """Persiste una encuesta COMPLETED (precondición de CT-12) y devuelve su id."""
    now = datetime.now(UTC)
    survey = SurveyModel(
        survey_id=uuid4(),
        client_id=client_id,
        status="COMPLETED",
        started_at=now,
        completed_at=now,
        updated_at=now,
    )
    session.add(survey)
    session.commit()
    return survey.survey_id


def _definitive(survey_id: UUID, category: FinancialCategory) -> ProfileEvaluation:
    return ProfileEvaluation(
        survey_id=survey_id,
        assigned_category=category,
        evaluation_status=EvaluationStatus.COMPLETED,
        total_score=Decimal("65.00"),
    )


def _provisional(survey_id: UUID) -> ProfileEvaluation:
    return ProfileEvaluation(
        survey_id=survey_id,
        assigned_category=FinancialCategory.UNDER_EVALUATION,
        evaluation_status=EvaluationStatus.ERROR,
        total_score=None,
    )


def _stored_profiles(session: Session) -> list[FinancialProfileModel]:
    return list(session.scalars(select(FinancialProfileModel)).all())


def test_save_category_when_client_has_no_profile_then_creates_it_with_decimal(
    migrated_session: Session,
) -> None:
    # Arrange
    survey_id = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)

    # Act
    profile = repo.save_category(
        CLIENT_ID, _definitive(survey_id, FinancialCategory.MODERATE)
    )

    # Assert: lo devuelto y lo persistido coinciden, con puntaje Decimal exacto.
    stored = _stored_profiles(migrated_session)
    assert len(stored) == 1
    assert stored[0].profile_id == profile.profile_id
    assert stored[0].client_id == CLIENT_ID
    assert stored[0].assigned_category == "MODERATE"
    assert isinstance(stored[0].total_score, Decimal)
    assert stored[0].total_score == Decimal("65.00")


def test_save_category_when_client_already_has_profile_then_updates_same_row(
    migrated_session: Session,
) -> None:
    # Arrange: perfil previo del cliente (BR-04: uno por cliente).
    first_survey = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)
    first = repo.save_category(
        CLIENT_ID, _definitive(first_survey, FinancialCategory.MODERATE)
    )
    second_survey = _completed_survey(migrated_session)

    # Act
    second = repo.save_category(
        CLIENT_ID, _definitive(second_survey, FinancialCategory.AGGRESSIVE)
    )

    # Assert: misma fila, ahora vinculada a la nueva encuesta.
    stored = _stored_profiles(migrated_session)
    assert len(stored) == 1
    assert second.profile_id == first.profile_id
    assert stored[0].survey_id == second_survey
    assert stored[0].assigned_category == "AGGRESSIVE"


def test_save_category_when_evaluation_is_provisional_then_stores_null_score(
    migrated_session: Session,
) -> None:
    # Arrange: respaldo provisional del Escenario 3 de REQ-01 (BR-06).
    survey_id = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)

    # Act
    profile = repo.save_category(CLIENT_ID, _provisional(survey_id))

    # Assert
    stored = _stored_profiles(migrated_session)
    assert len(stored) == 1
    assert stored[0].assigned_category == "UNDER_EVALUATION"
    assert stored[0].evaluation_status == "ERROR"
    assert stored[0].total_score is None
    assert profile.total_score is None


def test_save_category_when_evaluation_breaks_br06_then_rejects_and_keeps_profile(
    migrated_session: Session,
) -> None:
    # Arrange: perfil vigente válido y una evaluación incoherente (sin puntaje).
    survey_id = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)
    repo.save_category(CLIENT_ID, _definitive(survey_id, FinancialCategory.MODERATE))
    incoherent = ProfileEvaluation(
        survey_id=survey_id,
        assigned_category=FinancialCategory.AGGRESSIVE,
        evaluation_status=EvaluationStatus.COMPLETED,
        total_score=None,
    )

    # Act
    with pytest.raises(IntegrityError):
        repo.save_category(CLIENT_ID, incoherent)

    # Assert: la sesión sigue usable y el perfil conserva sus valores.
    stored = _stored_profiles(migrated_session)
    assert len(stored) == 1
    assert stored[0].assigned_category == "MODERATE"
    assert stored[0].total_score == Decimal("65.00")


def test_save_category_when_definitive_fails_then_provisional_works_in_same_session(
    migrated_session: Session,
) -> None:
    # Arrange: el guardado definitivo fallará por una encuesta inexistente (FK).
    valid_survey = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)
    broken = _definitive(uuid4(), FinancialCategory.MODERATE)

    # Act: flujo de CT-10, primero definitivo y luego provisional.
    with pytest.raises(IntegrityError):
        repo.save_category(CLIENT_ID, broken)
    profile = repo.save_category(CLIENT_ID, _provisional(valid_survey))

    # Assert: queda solo el perfil provisional.
    stored = _stored_profiles(migrated_session)
    assert len(stored) == 1
    assert stored[0].profile_id == profile.profile_id
    assert stored[0].evaluation_status == "ERROR"


def test_find_by_user_id_when_client_has_profile_then_returns_own_profile(
    migrated_session: Session,
) -> None:
    # Arrange
    survey_id = _completed_survey(migrated_session)
    repo = SqlAlchemyProfileRepository(migrated_session)
    saved = repo.save_category(
        CLIENT_ID, _definitive(survey_id, FinancialCategory.CONSERVATIVE)
    )

    # Act
    found = repo.find_by_user_id(CLIENT_ID)

    # Assert
    assert found is not None
    assert found.profile_id == saved.profile_id
    assert found.user_id == CLIENT_ID
    assert found.assigned_category == FinancialCategory.CONSERVATIVE


def test_find_by_user_id_when_only_other_client_has_profile_then_returns_none(
    migrated_session: Session,
) -> None:
    # Arrange: solo el otro cliente tiene perfil (Data Ownership).
    other_survey = _completed_survey(migrated_session, OTHER_CLIENT_ID)
    repo = SqlAlchemyProfileRepository(migrated_session)
    repo.save_category(
        OTHER_CLIENT_ID, _definitive(other_survey, FinancialCategory.MODERATE)
    )

    # Act
    found = repo.find_by_user_id(CLIENT_ID)

    # Assert
    assert found is None
    assert (
        migrated_session.scalar(select(func.count()).select_from(FinancialProfileModel))
        == 1
    )
