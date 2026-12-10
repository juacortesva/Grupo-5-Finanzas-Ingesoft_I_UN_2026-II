"""Pruebas de integración del catálogo y ciclo de vida de encuestas."""

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, event, func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from src.core.config import settings
from src.survey.enums import SurveyStatus
from src.survey.models import AnswerModel, QuestionModel, SurveyModel
from src.survey.repository import SqlAlchemySurveyRepository
from src.survey.schemas import Survey
from tests.seed_helpers import SEEDED_QUESTION_IDS

pytestmark = pytest.mark.integration

CLIENT_ID = UUID(settings.dev_user_1_id)
OTHER_CLIENT_ID = UUID(settings.dev_user_2_id)
STARTED_AT = datetime(2026, 12, 1, tzinfo=UTC)


def _build_survey(
    user_id: UUID = CLIENT_ID,
    status: SurveyStatus = SurveyStatus.DRAFT,
    survey_id: UUID | None = None,
    completed_at: datetime | None = None,
) -> Survey:
    """Construye una encuesta mínima válida para los casos del repositorio."""
    return Survey(
        survey_id=survey_id or uuid4(),
        user_id=user_id,
        status=status,
        started_at=STARTED_AT,
        completed_at=completed_at,
        questions=[],
        answers=[],
    )


def _count_rows(session: Session, model: type[Any]) -> int:
    """Cuenta filas persistidas del modelo indicado."""
    return session.scalar(select(func.count()).select_from(model)) or 0


def _persist_survey(
    session: Session,
    client_id: UUID,
    status: SurveyStatus,
    completed_at: datetime | None,
) -> UUID:
    """Inserta una encuesta de base para los casos sin transición previa."""
    survey_id = uuid4()
    session.add(
        SurveyModel(
            survey_id=survey_id,
            client_id=client_id,
            status=status.value,
            started_at=STARTED_AT,
            completed_at=completed_at,
            updated_at=STARTED_AT,
        )
    )
    session.commit()
    return survey_id


def _build_unclosable_case(
    session: Session,
    condition: str,
) -> tuple[UUID, UUID, SurveyStatus]:
    """Prepara una encuesta cerrada, ajena o ausente."""
    survey_id = uuid4()
    owner_id = OTHER_CLIENT_ID if condition == "foreign" else CLIENT_ID
    status = SurveyStatus.COMPLETED if condition == "closed" else SurveyStatus.DRAFT
    if condition != "missing":
        survey_id = _persist_survey(
            session,
            owner_id,
            status,
            STARTED_AT if condition == "closed" else None,
        )
    return survey_id, owner_id, status


def _save_draft_with_answer(
    session: Session,
    repository: SqlAlchemySurveyRepository,
) -> Survey:
    """Persiste un borrador con una respuesta para verificar su conservación."""
    draft = repository.save(_build_survey())
    assert draft is not None
    session.add(
        AnswerModel(
            survey_id=draft.survey_id,
            question_id=1,
            selected_option=2,
            option_value=Decimal("25.00"),
        )
    )
    session.commit()
    return draft


def _failing_statement_listener(
    expected_statement: str,
) -> Callable[..., None]:
    """Simula una interrupción tras ejecutar una escritura no confirmada."""

    def fail_after_statement(*args: Any) -> None:
        statement = args[2]
        parameters = args[3]
        if isinstance(statement, str) and statement.lstrip().upper().startswith(
            expected_statement
        ):
            raise OperationalError(
                statement, parameters, RuntimeError("conexión interrumpida")
            )

    return fail_after_statement


def _assert_save_fails(
    engine: Engine,
    repository: SqlAlchemySurveyRepository,
    survey: Survey,
    expected_statement: str,
) -> None:
    """Inyecta un fallo de conexión y exige que save lo propague."""
    listener = _failing_statement_listener(expected_statement)
    event.listen(engine, "after_cursor_execute", listener)
    try:
        with pytest.raises(OperationalError):
            repository.save(survey)
    finally:
        event.remove(engine, "after_cursor_execute", listener)


def test_list_active_questions_when_catalog_is_ordered_then_sorts_options(
    migrated_session: Session,
) -> None:
    """El catálogo ordena preguntas, opciones y sus valores decimales."""
    # Arrange: invierte el orden persistido de las preguntas.
    migrated_session.execute(
        update(QuestionModel)
        .where(QuestionModel.question_id == 1)
        .values(display_order=2)
    )
    migrated_session.execute(
        update(QuestionModel)
        .where(QuestionModel.question_id == 2)
        .values(display_order=1)
    )
    migrated_session.commit()
    repository = SqlAlchemySurveyRepository(migrated_session)

    # Act
    questions = repository.list_active_questions()

    # Assert: preguntas y opciones respetan sus órdenes y usan Decimal.
    assert [question.display_order for question in questions] == list(
        range(1, len(SEEDED_QUESTION_IDS) + 1)
    )
    assert [question.question_id for question in questions][:2] == [2, 1]
    assert all(
        [option.option_number for option in question.options] == [1, 2, 3]
        for question in questions
    )
    assert all(
        isinstance(option.value, Decimal)
        for question in questions
        for option in question.options
    )


def test_list_active_questions_when_question_is_inactive_then_excludes_it(
    migrated_session: Session,
) -> None:
    """Una pregunta desactivada persiste fuera del catálogo."""
    # Arrange
    migrated_session.execute(
        update(QuestionModel)
        .where(QuestionModel.question_id == 2)
        .values(is_active=False)
    )
    migrated_session.commit()
    repository = SqlAlchemySurveyRepository(migrated_session)

    # Act
    active_questions = repository.list_active_questions()

    # Assert: la pregunta desactivada persiste y no aparece en el catálogo.
    stored_active_ids = migrated_session.scalars(
        select(QuestionModel.question_id).where(QuestionModel.is_active.is_(True))
    ).all()
    assert [question.question_id for question in active_questions] == stored_active_ids
    assert [question.question_id for question in active_questions] == [
        qid for qid in SEEDED_QUESTION_IDS if qid != 2
    ]


def test_save_when_new_draft_then_persists_without_answers(
    migrated_session: Session,
) -> None:
    """Crear un borrador persiste una fila sin respuestas."""
    # Arrange
    repository = SqlAlchemySurveyRepository(migrated_session)
    survey = _build_survey()

    # Act
    saved = repository.save(survey)

    # Assert: se verifica tanto el DTO como las filas de la base.
    stored = migrated_session.get(SurveyModel, survey.survey_id)
    assert saved is not None
    assert saved.survey_id == survey.survey_id
    assert saved.answers == []
    assert stored is not None
    assert stored.status == SurveyStatus.DRAFT.value
    assert stored.completed_at is None
    assert _count_rows(migrated_session, AnswerModel) == 0


def test_save_when_client_already_has_draft_then_returns_existing_draft(
    migrated_session: Session,
) -> None:
    """Un segundo inicio devuelve el borrador persistido del mismo cliente."""
    # Arrange
    repository = SqlAlchemySurveyRepository(migrated_session)
    first = repository.save(_build_survey())
    second_input = _build_survey()

    # Act
    second = repository.save(second_input)

    # Assert
    drafts = migrated_session.scalars(
        select(SurveyModel).where(SurveyModel.status == SurveyStatus.DRAFT.value)
    ).all()
    assert first is not None
    assert second is not None
    assert second.survey_id == first.survey_id
    assert second.survey_id != second_input.survey_id
    assert len(drafts) == 1


def test_save_when_owner_closes_draft_then_persists_completed_at(
    migrated_session: Session,
) -> None:
    """Cerrar el borrador propio conserva respuestas y fija completed_at."""
    # Arrange
    repository = SqlAlchemySurveyRepository(migrated_session)
    draft = _save_draft_with_answer(migrated_session, repository)
    completed_at = datetime(2026, 12, 2, tzinfo=UTC)
    completed = _build_survey(
        status=SurveyStatus.COMPLETED,
        survey_id=draft.survey_id,
        completed_at=completed_at,
    )

    # Act
    saved = repository.save(completed)

    # Assert
    stored = migrated_session.get(SurveyModel, draft.survey_id)
    answer = migrated_session.scalars(select(AnswerModel)).one()
    assert saved is not None
    assert stored is not None
    assert stored.status == SurveyStatus.COMPLETED.value
    assert stored.completed_at == completed_at
    assert answer.option_value == Decimal("25.00")


@pytest.mark.parametrize("condition", ["closed", "foreign", "missing"])
def test_save_when_draft_cannot_be_closed_then_returns_none_without_changes(
    migrated_session: Session,
    condition: str,
) -> None:
    """Encuestas cerradas, ajenas o inexistentes no sufren cambios."""
    # Arrange
    survey_id, owner_id, initial_status = _build_unclosable_case(
        migrated_session, condition
    )
    repository = SqlAlchemySurveyRepository(migrated_session)
    completed = _build_survey(
        survey_id=survey_id,
        status=SurveyStatus.COMPLETED,
        completed_at=datetime(2026, 12, 2, tzinfo=UTC),
    )

    # Act
    saved = repository.save(completed)

    # Assert
    stored = migrated_session.get(SurveyModel, survey_id)
    assert saved is None
    if condition == "missing":
        assert stored is None
    else:
        assert stored is not None
        assert stored.client_id == owner_id
        assert stored.status == initial_status.value
        assert stored.completed_at == (STARTED_AT if condition == "closed" else None)


@pytest.mark.parametrize("operation", ["create", "close"])
def test_save_when_database_operation_fails_then_rolls_back_and_propagates(
    migrated_session: Session,
    migrated_engine: Engine,
    operation: str,
) -> None:
    """Un fallo técnico se propaga y no deja escrituras parciales."""
    # Arrange: prepara una transición y simula el corte antes de escribir.
    repository = SqlAlchemySurveyRepository(migrated_session)
    draft = repository.save(_build_survey()) if operation == "close" else None
    expected_statement = "UPDATE SURVEY" if draft else "INSERT INTO SURVEY"
    survey = (
        _build_survey(
            status=SurveyStatus.COMPLETED,
            survey_id=draft.survey_id,
            completed_at=datetime(2026, 12, 2, tzinfo=UTC),
        )
        if draft
        else _build_survey()
    )
    # Act
    _assert_save_fails(migrated_engine, repository, survey, expected_statement)

    # Assert: la creación no deja fila y el cierre conserva el borrador.
    if draft is None:
        assert _count_rows(migrated_session, SurveyModel) == 0
    else:
        stored = migrated_session.get(SurveyModel, draft.survey_id)
        assert stored is not None
        assert stored.status == SurveyStatus.DRAFT.value
        assert stored.completed_at is None
