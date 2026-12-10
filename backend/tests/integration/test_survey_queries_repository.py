"""Integración SCRUM-25: consultas por propietario en SqlAlchemySurveyRepository.

Verifica CT-04 (`find_draft_by_user_id`) y CT-07 (`find_by_id`) contra el
esquema real de PostgreSQL migrado por Alembic: retorno de borrador con
respuestas en `Decimal` y catálogo activo ordenado, exclusión de encuestas
cerradas o ajenas, privacidad ante recursos inexistentes y propagación de
fallos de conexión.
"""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from src.core.config import settings
from src.survey.enums import SurveyStatus
from src.survey.models import AnswerModel, QuestionModel, SurveyModel
from src.survey.repository import SqlAlchemySurveyRepository
from tests.seed_helpers import SEEDED_QUESTION_IDS

pytestmark = pytest.mark.integration

CLIENT_1_ID = UUID(settings.dev_user_1_id)
CLIENT_2_ID = UUID(settings.dev_user_2_id)
INVALID_DB_URL = "postgresql+psycopg://invalid:invalid@127.0.0.1:1/unreachable_test_db"


def _build_survey(client_id: UUID, status: SurveyStatus) -> SurveyModel:
    now = datetime.now(UTC)
    return SurveyModel(
        survey_id=uuid4(),
        client_id=client_id,
        status=status.value,
        started_at=now,
        completed_at=now if status == SurveyStatus.COMPLETED else None,
        updated_at=now,
    )


def _add_answer(
    session: Session,
    survey_id: UUID,
    question_id: int,
    option_value: Decimal,
) -> None:
    session.add(
        AnswerModel(
            survey_id=survey_id,
            question_id=question_id,
            selected_option=1,
            option_value=option_value,
        )
    )


def _add_question(
    session: Session,
    question_id: int,
    display_order: int,
    is_active: bool,
) -> None:
    session.add(
        QuestionModel(
            question_id=question_id,
            text=f"Pregunta de prueba {question_id}",
            weight=Decimal("1.50"),
            display_order=display_order,
            is_required=True,
            is_active=is_active,
        )
    )


def _count_client_surveys(
    session: Session,
    client_id: UUID,
    status: SurveyStatus | None = None,
) -> int:
    stmt = (
        select(func.count())
        .select_from(SurveyModel)
        .where(SurveyModel.client_id == client_id)
    )
    if status is not None:
        stmt = stmt.where(SurveyModel.status == status.value)
    return session.scalar(stmt) or 0


def _count_survey_answers(session: Session, survey_id: UUID) -> int:
    stmt = (
        select(func.count())
        .select_from(AnswerModel)
        .where(AnswerModel.survey_id == survey_id)
    )
    return session.scalar(stmt) or 0


@contextmanager
def _broken_session() -> Generator[Session, None, None]:
    """Abre una sesión sobre un motor PostgreSQL inalcanzable."""
    engine = create_engine(
        INVALID_DB_URL,
        connect_args={"connect_timeout": 1},
    )
    factory = sessionmaker(bind=engine, autoflush=False)
    try:
        with factory() as session:
            yield session
    finally:
        engine.dispose()


def test_find_draft_when_exists_then_returns_answers_and_ordered_catalog(
    migrated_session: Session,
) -> None:
    # Arrange: borrador con respuestas Decimal y catálogo activo/inactivo (CT-04).
    persisted = _build_survey(CLIENT_1_ID, SurveyStatus.DRAFT)
    migrated_session.add(persisted)
    _add_answer(migrated_session, persisted.survey_id, 1, Decimal("25.50"))
    _add_answer(migrated_session, persisted.survey_id, 2, Decimal("10.00"))
    _add_question(migrated_session, question_id=110, display_order=120, is_active=True)
    _add_question(migrated_session, question_id=111, display_order=110, is_active=True)
    _add_question(migrated_session, question_id=112, display_order=115, is_active=False)
    migrated_session.commit()
    migrated_session.expire_all()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    draft = repo.find_draft_by_user_id(CLIENT_1_ID)

    # Assert: respuestas Decimal, catálogo activo ordenado y estado persistido intacto.
    assert draft is not None
    assert draft.survey_id == persisted.survey_id
    assert draft.user_id == CLIENT_1_ID
    assert draft.status == SurveyStatus.DRAFT
    assert draft.completed_at is None
    answers_by_q = {ans.question_id: ans for ans in draft.answers}
    assert set(answers_by_q) == {1, 2}
    assert isinstance(answers_by_q[1].option_value, Decimal)
    assert answers_by_q[1].option_value == Decimal("25.50")
    assert answers_by_q[2].option_value == Decimal("10.00")
    assert [q.question_id for q in draft.questions] == [
        *SEEDED_QUESTION_IDS,
        111,
        110,
    ]
    assert [opt.option_number for opt in draft.questions[0].options] == [1, 2, 3]
    assert isinstance(draft.questions[0].weight, Decimal)
    assert _count_client_surveys(migrated_session, CLIENT_1_ID, SurveyStatus.DRAFT) == 1
    assert _count_survey_answers(migrated_session, persisted.survey_id) == 2


def test_find_draft_when_no_draft_exists_then_returns_none(
    migrated_session: Session,
) -> None:
    # Arrange: solo otro cliente tiene un borrador activo (CT-04, BR-02).
    migrated_session.add(_build_survey(CLIENT_2_ID, SurveyStatus.DRAFT))
    migrated_session.commit()
    migrated_session.expire_all()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    draft = repo.find_draft_by_user_id(CLIENT_1_ID)

    # Assert: no se filtra el borrador ajeno y la base conserva su estado.
    assert draft is None
    assert _count_client_surveys(migrated_session, CLIENT_1_ID) == 0
    assert _count_client_surveys(migrated_session, CLIENT_2_ID, SurveyStatus.DRAFT) == 1


def test_find_draft_when_only_completed_exist_then_returns_none(
    migrated_session: Session,
) -> None:
    # Arrange: el cliente únicamente tiene encuestas COMPLETED (CT-04).
    migrated_session.add(_build_survey(CLIENT_1_ID, SurveyStatus.COMPLETED))
    migrated_session.add(_build_survey(CLIENT_1_ID, SurveyStatus.COMPLETED))
    migrated_session.commit()
    migrated_session.expire_all()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    draft = repo.find_draft_by_user_id(CLIENT_1_ID)

    # Assert: sin DRAFT devuelve None y conserva las encuestas cerradas.
    assert draft is None
    completed = _count_client_surveys(
        migrated_session, CLIENT_1_ID, SurveyStatus.COMPLETED
    )
    assert completed == 2
    assert _count_client_surveys(migrated_session, CLIENT_1_ID, SurveyStatus.DRAFT) == 0


@pytest.mark.parametrize("status", [SurveyStatus.DRAFT, SurveyStatus.COMPLETED])
def test_find_by_id_when_survey_belongs_to_owner_then_returns_survey(
    migrated_session: Session,
    status: SurveyStatus,
) -> None:
    # Arrange: encuesta propia en DRAFT o COMPLETED con una respuesta (CT-07).
    persisted = _build_survey(CLIENT_1_ID, status)
    migrated_session.add(persisted)
    _add_answer(migrated_session, persisted.survey_id, 1, Decimal("20.00"))
    migrated_session.commit()
    migrated_session.expire_all()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    found = repo.find_by_id(persisted.survey_id, CLIENT_1_ID)

    # Assert: devuelve encuesta, respuestas Decimal, catálogo y coincide con la BD.
    assert found is not None
    assert found.survey_id == persisted.survey_id
    assert found.user_id == CLIENT_1_ID
    assert found.status == status
    assert (found.completed_at is not None) == (status == SurveyStatus.COMPLETED)
    assert len(found.answers) == 1
    assert isinstance(found.answers[0].option_value, Decimal)
    assert found.answers[0].option_value == Decimal("20.00")
    assert [q.question_id for q in found.questions] == SEEDED_QUESTION_IDS
    stored = migrated_session.get(SurveyModel, persisted.survey_id)
    assert stored is not None
    assert (stored.client_id, stored.status) == (CLIENT_1_ID, status.value)
    assert _count_survey_answers(migrated_session, persisted.survey_id) == 1


@pytest.mark.parametrize("status", [SurveyStatus.DRAFT, SurveyStatus.COMPLETED])
def test_find_by_id_when_survey_is_from_other_client_then_returns_none(
    migrated_session: Session,
    status: SurveyStatus,
) -> None:
    # Arrange: encuesta perteneciente a otro cliente (CT-07, privacidad ADR-0006).
    persisted = _build_survey(CLIENT_1_ID, status)
    migrated_session.add(persisted)
    migrated_session.commit()
    migrated_session.expire_all()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    found = repo.find_by_id(persisted.survey_id, CLIENT_2_ID)

    # Assert: devuelve None sin revelar existencia ni alterar el registro original.
    assert found is None
    stored = migrated_session.get(SurveyModel, persisted.survey_id)
    assert stored is not None
    assert (stored.client_id, stored.status) == (CLIENT_1_ID, status.value)


def test_find_by_id_when_survey_does_not_exist_then_returns_none(
    migrated_session: Session,
) -> None:
    # Arrange: existe otra encuesta del cliente, pero se consulta un ID inexistente.
    migrated_session.add(_build_survey(CLIENT_1_ID, SurveyStatus.DRAFT))
    migrated_session.commit()
    migrated_session.expire_all()
    missing_id = uuid4()
    repo = SqlAlchemySurveyRepository(migrated_session)

    # Act
    found = repo.find_by_id(missing_id, CLIENT_1_ID)

    # Assert: devuelve None y el estado persistido no cambia.
    assert found is None
    assert migrated_session.get(SurveyModel, missing_id) is None
    assert _count_client_surveys(migrated_session, CLIENT_1_ID) == 1


def test_find_draft_when_connection_fails_then_raises_operational_error() -> None:
    # Arrange: sesión apuntando a un servidor PostgreSQL inalcanzable (CT-04).
    with _broken_session() as broken_session:
        repo = SqlAlchemySurveyRepository(broken_session)

        # Act
        with pytest.raises(OperationalError) as error:
            repo.find_draft_by_user_id(CLIENT_1_ID)

    # Assert: el fallo técnico se propaga como excepción, nunca como None.
    assert isinstance(error.value, OperationalError)


def test_find_by_id_when_connection_fails_then_raises_operational_error() -> None:
    # Arrange: sesión apuntando a un servidor PostgreSQL inalcanzable (CT-07).
    with _broken_session() as broken_session:
        repo = SqlAlchemySurveyRepository(broken_session)

        # Act
        with pytest.raises(OperationalError) as error:
            repo.find_by_id(uuid4(), CLIENT_1_ID)

    # Assert: el fallo técnico se propaga como excepción, nunca como None.
    assert isinstance(error.value, OperationalError)
