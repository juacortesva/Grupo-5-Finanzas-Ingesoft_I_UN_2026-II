"""Integración SCRUM-24: la base rechaza datos que violan REQ-01 (criterio 5).

Las restricciones se verifican sobre el esquema creado por Alembic: un segundo
`DRAFT` por cliente (BR-02), dos respuestas a la misma pregunta, perfiles
incoherentes con BR-06, un perfil por cliente y el correo único.
"""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.categorization.models import FinancialProfileModel
from src.core.config import settings
from src.core.models import ClientModel
from src.survey.models import AnswerModel, SurveyModel

pytestmark = pytest.mark.integration

CLIENT_ID = UUID(settings.dev_user_1_id)
QUESTION_ID = 1


def _survey(status: str, client_id: UUID = CLIENT_ID) -> SurveyModel:
    now = datetime.now(UTC)
    return SurveyModel(
        survey_id=uuid4(),
        client_id=client_id,
        status=status,
        started_at=now,
        completed_at=now if status == "COMPLETED" else None,
        updated_at=now,
    )


def _profile(
    survey_id: UUID,
    category: str,
    status: str,
    score: Decimal | None,
) -> FinancialProfileModel:
    return FinancialProfileModel(
        client_id=CLIENT_ID,
        survey_id=survey_id,
        assigned_category=category,
        evaluation_status=status,
        total_score=score,
        assigned_at=datetime.now(UTC),
    )


def _count(session: Session, model: type[object]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_insert_survey_when_client_already_has_draft_then_database_rejects_it(
    migrated_session: Session,
) -> None:
    # Arrange: el cliente ya tiene un borrador persistido (BR-02).
    migrated_session.add(_survey("DRAFT"))
    migrated_session.commit()

    # Act
    with pytest.raises(IntegrityError) as error:
        migrated_session.add(_survey("DRAFT"))
        migrated_session.commit()
    migrated_session.rollback()

    # Assert: se viola el índice parcial y sigue habiendo un único borrador.
    assert "uq_survey_single_draft_per_client" in str(error.value)
    drafts = migrated_session.scalar(
        select(func.count()).where(
            SurveyModel.client_id == CLIENT_ID, SurveyModel.status == "DRAFT"
        )
    )
    assert drafts == 1


def test_insert_survey_when_previous_one_is_completed_then_new_draft_is_allowed(
    migrated_session: Session,
) -> None:
    # Arrange: una encuesta COMPLETED no cuenta para el índice parcial.
    migrated_session.add(_survey("COMPLETED"))
    migrated_session.commit()

    # Act
    migrated_session.add(_survey("DRAFT"))
    migrated_session.commit()

    # Assert
    assert _count(migrated_session, SurveyModel) == 2


def test_insert_answer_when_question_already_answered_then_database_rejects_it(
    migrated_session: Session,
) -> None:
    # Arrange: una respuesta guardada para la pregunta 1 de la encuesta.
    survey = _survey("DRAFT")
    migrated_session.add(survey)
    migrated_session.add(
        AnswerModel(
            survey_id=survey.survey_id,
            question_id=QUESTION_ID,
            selected_option=1,
            option_value=Decimal("15.00"),
        )
    )
    migrated_session.commit()

    # Act
    with pytest.raises(IntegrityError) as error:
        migrated_session.add(
            AnswerModel(
                survey_id=survey.survey_id,
                question_id=QUESTION_ID,
                selected_option=2,
                option_value=Decimal("30.00"),
            )
        )
        migrated_session.commit()
    migrated_session.rollback()

    # Assert: sigue una sola respuesta y conserva el valor original.
    assert "uq_answer_survey_question" in str(error.value)
    answers = migrated_session.scalars(select(AnswerModel)).all()
    assert len(answers) == 1
    assert answers[0].option_value == Decimal("15.00")


@pytest.mark.parametrize(
    ("category", "status", "score"),
    [
        ("MODERATE", "COMPLETED", None),
        ("UNDER_EVALUATION", "COMPLETED", Decimal("10.00")),
        ("MODERATE", "ERROR", None),
        ("UNDER_EVALUATION", "ERROR", Decimal("10.00")),
    ],
)
def test_insert_profile_when_combination_breaks_br06_then_database_rejects_it(
    migrated_session: Session,
    category: str,
    status: str,
    score: Decimal | None,
) -> None:
    # Arrange: encuesta cerrada a la que apuntaría el perfil.
    survey = _survey("COMPLETED")
    migrated_session.add(survey)
    migrated_session.commit()

    # Act: BR-06 exige ERROR/UNDER_EVALUATION/NULL o COMPLETED/categoría/puntaje.
    with pytest.raises(IntegrityError) as error:
        migrated_session.add(_profile(survey.survey_id, category, status, score))
        migrated_session.commit()
    migrated_session.rollback()

    # Assert
    assert "ck_financial_profile_br06_coherence" in str(error.value)
    assert _count(migrated_session, FinancialProfileModel) == 0


@pytest.mark.parametrize(
    ("category", "status", "score"),
    [
        ("MODERATE", "COMPLETED", Decimal("65.00")),
        ("UNDER_EVALUATION", "ERROR", None),
    ],
)
def test_insert_profile_when_combination_is_coherent_then_it_is_stored(
    migrated_session: Session,
    category: str,
    status: str,
    score: Decimal | None,
) -> None:
    # Arrange
    survey = _survey("COMPLETED")
    migrated_session.add(survey)
    migrated_session.commit()

    # Act
    migrated_session.add(_profile(survey.survey_id, category, status, score))
    migrated_session.commit()

    # Assert: lo persistido conserva los campos, con puntaje en Decimal.
    stored = migrated_session.scalars(select(FinancialProfileModel)).one()
    assert (stored.assigned_category, stored.evaluation_status) == (category, status)
    assert stored.total_score == score


def test_insert_profile_when_client_already_has_one_then_database_rejects_it(
    migrated_session: Session,
) -> None:
    # Arrange: el cliente ya tiene su perfil vigente (BR-04).
    survey = _survey("COMPLETED")
    migrated_session.add(survey)
    migrated_session.commit()
    migrated_session.add(
        _profile(survey.survey_id, "MODERATE", "COMPLETED", Decimal("65.00"))
    )
    migrated_session.commit()

    # Act
    with pytest.raises(IntegrityError):
        migrated_session.add(
            _profile(survey.survey_id, "CONSERVATIVE", "COMPLETED", Decimal("30.00"))
        )
        migrated_session.commit()
    migrated_session.rollback()

    # Assert: sigue un solo perfil, el original.
    stored = migrated_session.scalars(select(FinancialProfileModel)).one()
    assert stored.assigned_category == "MODERATE"


def test_insert_client_when_email_already_exists_then_database_rejects_it(
    migrated_session: Session,
) -> None:
    # Arrange: cliente existente con el correo ana@unal.edu.co.
    migrated_session.add(ClientModel(email="ana@unal.edu.co"))
    migrated_session.commit()

    # Act
    with pytest.raises(IntegrityError):
        migrated_session.add(ClientModel(email="ana@unal.edu.co"))
        migrated_session.commit()
    migrated_session.rollback()

    # Assert: la tabla conserva exactamente un registro con ese correo.
    same_email = migrated_session.scalar(
        select(func.count())
        .select_from(ClientModel)
        .where(ClientModel.email == "ana@unal.edu.co")
    )
    assert same_email == 1
