"""Integración SCRUM-14: persistencia progresiva de respuestas (CT-08).

Verifica el contrato `docs/contracts/08-repo-save-answer.md` de
`SqlAlchemySurveyRepository` sobre el esquema real creado por Alembic:
guardado inicial, actualización sin duplicar la fila, actualización de
`updated_at`, rechazo sin escritura de encuestas cerradas, ajenas o
inexistentes, y que la sesión siga utilizable tras una violación de
integridad por `question_id` inexistente.
"""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.config import settings
from src.survey.models import AnswerModel, SurveyModel
from src.survey.repository import SqlAlchemySurveyRepository
from src.survey.schemas import Answer

pytestmark = pytest.mark.integration

CLIENT_ID = UUID(settings.dev_user_1_id)
OTHER_CLIENT_ID = UUID(settings.dev_user_2_id)
QUESTION_ID = 1


def _survey(status: str, client_id: UUID = CLIENT_ID) -> SurveyModel:
    """Construye una encuesta persistible con el estado y dueño indicados."""
    now = datetime.now(UTC)
    return SurveyModel(
        survey_id=uuid4(),
        client_id=client_id,
        status=status,
        started_at=now,
        completed_at=now if status == "COMPLETED" else None,
        updated_at=now,
    )


def _count(session: Session, model: type[object]) -> int:
    """Cuenta las filas realmente persistidas de `model`."""
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_save_answer_when_new_answer_in_own_draft_then_persists_it(
    migrated_session: Session,
) -> None:
    # Arrange: encuesta DRAFT del cliente y una respuesta nueva (pregunta 1).
    survey = _survey("DRAFT")
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    answer = Answer(
        question_id=QUESTION_ID,
        selected_option=2,
        option_value=Decimal("30.00"),
    )

    # Act
    applied = repo.save_answer(survey.survey_id, CLIENT_ID, answer)

    # Assert: devuelve True y la fila queda persistida con el valor enviado.
    assert applied is True
    stored = migrated_session.scalars(
        select(AnswerModel).where(
            AnswerModel.survey_id == survey.survey_id,
            AnswerModel.question_id == QUESTION_ID,
        )
    ).one()
    assert stored.selected_option == 2
    assert stored.option_value == Decimal("30.00")


def test_save_answer_when_question_answered_again_then_updates_single_row(
    migrated_session: Session,
) -> None:
    # Arrange: primera respuesta ya persistida para la pregunta 1.
    survey = _survey("DRAFT")
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    first = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )
    assert repo.save_answer(survey.survey_id, CLIENT_ID, first) is True

    # Act: se responde otra vez la misma pregunta con un valor distinto.
    second = Answer(
        question_id=QUESTION_ID,
        selected_option=2,
        option_value=Decimal("30.00"),
    )
    applied = repo.save_answer(survey.survey_id, CLIENT_ID, second)

    # Assert: sigue habiendo una sola fila, con el nuevo valor.
    assert applied is True
    rows = migrated_session.scalars(
        select(AnswerModel).where(AnswerModel.survey_id == survey.survey_id)
    ).all()
    assert len(rows) == 1
    assert rows[0].selected_option == 2
    assert rows[0].option_value == Decimal("30.00")


def test_save_answer_when_answer_saved_then_survey_updated_at_changes(
    migrated_session: Session,
) -> None:
    # Arrange: encuesta con `updated_at` fijado en el pasado.
    past = datetime(2020, 1, 1, tzinfo=UTC)
    survey = _survey("DRAFT")
    survey.updated_at = past
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    answer = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )

    # Act
    repo.save_answer(survey.survey_id, CLIENT_ID, answer)

    # Assert: el sello de modificación queda posterior al valor previo.
    updated_at = migrated_session.scalar(
        select(SurveyModel.updated_at).where(SurveyModel.survey_id == survey.survey_id)
    )
    assert updated_at is not None
    assert updated_at > past


def test_save_answer_when_survey_completed_then_returns_false_without_writing(
    migrated_session: Session,
) -> None:
    # Arrange: encuesta ya cerrada del propio cliente.
    survey = _survey("COMPLETED")
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    answer = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )

    # Act
    applied = repo.save_answer(survey.survey_id, CLIENT_ID, answer)

    # Assert (BR-03): no se escribe nada sobre una encuesta completada.
    assert applied is False
    assert _count(migrated_session, AnswerModel) == 0


def test_save_answer_when_survey_owned_by_another_client_then_returns_false(
    migrated_session: Session,
) -> None:
    # Arrange: encuesta DRAFT que pertenece a otro cliente (defensa en profundidad).
    survey = _survey("DRAFT", client_id=OTHER_CLIENT_ID)
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    answer = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )

    # Act
    applied = repo.save_answer(survey.survey_id, CLIENT_ID, answer)

    # Assert: devuelve False y no escribe nada.
    assert applied is False
    assert _count(migrated_session, AnswerModel) == 0


def test_save_answer_when_survey_does_not_exist_then_returns_false_without_writing(
    migrated_session: Session,
) -> None:
    # Arrange: identificador de encuesta que no existe en la base.
    repo = SqlAlchemySurveyRepository(migrated_session)
    answer = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )

    # Act
    applied = repo.save_answer(uuid4(), CLIENT_ID, answer)

    # Assert: devuelve False y no escribe nada.
    assert applied is False
    assert _count(migrated_session, AnswerModel) == 0


def test_save_answer_when_question_missing_then_rolls_back_and_keeps_session_usable(
    migrated_session: Session,
) -> None:
    # Arrange: encuesta DRAFT propia y una respuesta con question_id inexistente.
    survey = _survey("DRAFT")
    migrated_session.add(survey)
    migrated_session.commit()
    repo = SqlAlchemySurveyRepository(migrated_session)
    invalid = Answer(
        question_id=99,
        selected_option=1,
        option_value=Decimal("15.00"),
    )

    # Act: la violación de clave foránea lanza el error de integridad.
    with pytest.raises(IntegrityError):
        repo.save_answer(survey.survey_id, CLIENT_ID, invalid)

    # Assert: el rollback deja la sesión utilizable y no persiste la respuesta.
    valid = Answer(
        question_id=QUESTION_ID,
        selected_option=1,
        option_value=Decimal("15.00"),
    )
    assert repo.save_answer(survey.survey_id, CLIENT_ID, valid) is True
    rows = migrated_session.scalars(
        select(AnswerModel).where(AnswerModel.survey_id == survey.survey_id)
    ).all()
    assert len(rows) == 1
    assert rows[0].option_value == Decimal("15.00")
