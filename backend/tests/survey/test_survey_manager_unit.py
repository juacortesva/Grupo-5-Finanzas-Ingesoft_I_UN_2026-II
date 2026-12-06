"""Pruebas unitarias de `SurveyManager` con dobles en memoria (sin base de datos).

Cada prueba corresponde a una postcondición o a una fila de la tabla de fallos
de CT-03 (start_survey), CT-06 (save_answer), la reanudación del borrador
(BR-02) y CT-09 (complete_survey).
"""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from src.categorization.enums import EvaluationStatus, FinancialCategory
from src.core.exceptions import (
    EvaluationPersistenceError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from src.survey.enums import SurveyStatus
from src.survey.schemas import Answer, SaveAnswerRequest, Survey
from src.survey.service import SurveyManager
from tests.doubles.survey_doubles import (
    InMemorySurveyRepository,
    StubCategorizationService,
    build_catalog,
    build_survey,
)

USER_ID = uuid4()
OTHER_USER_ID = uuid4()


def _make_manager(
    repo: InMemorySurveyRepository | None = None,
    stub: StubCategorizationService | None = None,
) -> tuple[SurveyManager, InMemorySurveyRepository, StubCategorizationService]:
    repo = repo or InMemorySurveyRepository(build_catalog())
    stub = stub or StubCategorizationService()
    return SurveyManager(repo, stub), repo, stub


def _answered_draft(repo: InMemorySurveyRepository, user_id: UUID) -> Survey:
    answers = [
        Answer(question_id=q.question_id, selected_option=1, option_value=Decimal("10"))
        for q in repo.questions
    ]
    return repo.add(build_survey(user_id, repo.questions, answers))


# ---------------------------------------------------------------- CT-03


def test_start_survey_when_no_draft_then_creates_draft_with_catalog() -> None:
    # Arrange
    manager, repo, _ = _make_manager()

    # Act
    survey = manager.start_survey(USER_ID)

    # Assert
    assert survey.status == SurveyStatus.DRAFT
    assert survey.user_id == USER_ID
    assert len(survey.questions) == len(repo.questions)
    assert survey.answers == []
    assert repo.find_draft_by_user_id(USER_ID) == survey


def test_start_survey_when_draft_exists_then_returns_same_draft_br02() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    existing = repo.add(build_survey(USER_ID, repo.questions))

    # Act
    survey = manager.start_survey(USER_ID)

    # Assert
    assert survey.survey_id == existing.survey_id
    assert repo.save_calls == 0


@pytest.mark.parametrize("catalog_size", [0, 11])
def test_start_survey_when_catalog_out_of_bounds_then_raises_br01(
    catalog_size: int,
) -> None:
    # Arrange
    repo = InMemorySurveyRepository(build_catalog(catalog_size))
    manager, _, _ = _make_manager(repo)

    # Act & Assert
    with pytest.raises(RuntimeError):
        manager.start_survey(USER_ID)
    assert repo.surveys == {}


def test_start_survey_when_persistence_fails_then_propagates_error() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    repo.fail_on_save = True

    # Act & Assert
    with pytest.raises(RuntimeError):
        manager.start_survey(USER_ID)
    assert repo.surveys == {}


# ------------------------------------------------------- Reanudación (BR-02)


def test_resume_survey_when_draft_exists_then_returns_saved_answers() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = _answered_draft(repo, USER_ID)

    # Act
    resumed = manager.resume_survey(USER_ID)

    # Assert
    assert resumed is not None
    assert resumed.survey_id == draft.survey_id
    assert resumed.answers == draft.answers


def test_resume_survey_when_no_draft_then_returns_none() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    repo.add(build_survey(USER_ID, repo.questions, status=SurveyStatus.COMPLETED))

    # Act
    resumed = manager.resume_survey(USER_ID)

    # Assert
    assert resumed is None


# ---------------------------------------------------------------- CT-06


def test_save_answer_when_valid_option_then_stores_server_resolved_value() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))
    payload = SaveAnswerRequest(question_id=1, selected_option=2)

    # Act
    manager.save_answer(draft.survey_id, USER_ID, payload)

    # Assert (option_value sale del catálogo, nunca del cliente)
    assert repo.surveys[draft.survey_id].answers == [
        Answer(question_id=1, selected_option=2, option_value=Decimal("20.00"))
    ]


def test_save_answer_when_question_answered_again_then_keeps_last_answer() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))
    first = SaveAnswerRequest(question_id=1, selected_option=1)
    manager.save_answer(draft.survey_id, USER_ID, first)

    # Act
    second = SaveAnswerRequest(question_id=1, selected_option=2)
    manager.save_answer(draft.survey_id, USER_ID, second)

    # Assert
    stored = repo.surveys[draft.survey_id].answers
    assert len(stored) == 1
    assert stored[0].selected_option == 2


def test_save_answer_when_same_answer_repeated_then_state_is_idempotent() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))
    payload = SaveAnswerRequest(question_id=1, selected_option=1)
    manager.save_answer(draft.survey_id, USER_ID, payload)
    before = repo.surveys[draft.survey_id]

    # Act
    manager.save_answer(draft.survey_id, USER_ID, payload)

    # Assert
    assert repo.surveys[draft.survey_id].answers == before.answers


@pytest.mark.parametrize(
    "owner_id", [None, OTHER_USER_ID], ids=["inexistente", "de_otro_cliente"]
)
def test_save_answer_when_survey_not_owned_then_raises_not_found(
    owner_id: UUID | None,
) -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    survey_id = uuid4()
    if owner_id is not None:
        survey_id = repo.add(build_survey(owner_id, repo.questions)).survey_id
    payload = SaveAnswerRequest(question_id=1, selected_option=1)

    # Act & Assert (inexistente y ajena son indistinguibles, ADR-0006)
    with pytest.raises(NotFoundError):
        manager.save_answer(survey_id, USER_ID, payload)
    assert all(s.answers == [] for s in repo.surveys.values())


def test_save_answer_when_survey_completed_then_raises_invalid_state_br03() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    closed = repo.add(
        build_survey(USER_ID, repo.questions, status=SurveyStatus.COMPLETED)
    )
    payload = SaveAnswerRequest(question_id=1, selected_option=1)

    # Act & Assert
    with pytest.raises(InvalidStateError):
        manager.save_answer(closed.survey_id, USER_ID, payload)
    assert repo.surveys[closed.survey_id].answers == []


def test_save_answer_when_closed_concurrently_then_raises_invalid_state() -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))
    repo.simulate_concurrent_close = True
    payload = SaveAnswerRequest(question_id=1, selected_option=1)

    # Act & Assert
    with pytest.raises(InvalidStateError):
        manager.save_answer(draft.survey_id, USER_ID, payload)
    assert repo.surveys[draft.survey_id].answers == []


@pytest.mark.parametrize(
    ("question_id", "selected_option"),
    [(99, 1), (1, 9)],
    ids=["pregunta_inexistente", "opcion_ajena_a_la_pregunta"],
)
def test_save_answer_when_invalid_question_or_option_then_raises_validation(
    question_id: int, selected_option: int
) -> None:
    # Arrange
    manager, repo, _ = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))
    payload = SaveAnswerRequest(
        question_id=question_id, selected_option=selected_option
    )

    # Act & Assert
    with pytest.raises(ValidationError):
        manager.save_answer(draft.survey_id, USER_ID, payload)
    assert repo.surveys[draft.survey_id].answers == []


# ---------------------------------------------------------------- CT-09


def test_complete_survey_when_all_answered_then_closes_and_evaluates() -> None:
    # Arrange
    manager, repo, stub = _make_manager()
    draft = _answered_draft(repo, USER_ID)

    # Act
    result = manager.complete_survey(draft.survey_id, USER_ID)

    # Assert
    closed = repo.surveys[draft.survey_id]
    assert closed.status == SurveyStatus.COMPLETED
    assert closed.completed_at is not None
    assert result.evaluation_status == EvaluationStatus.COMPLETED
    assert len(stub.calls) == 1
    user_id, survey_id, scored = stub.calls[0]
    assert (user_id, survey_id) == (USER_ID, draft.survey_id)
    assert [a.weight for a in scored] == [q.weight for q in repo.questions]
    assert all(isinstance(a.option_value, Decimal) for a in scored)


def test_complete_survey_when_required_missing_then_stays_draft_br03() -> None:
    # Arrange
    manager, repo, stub = _make_manager()
    draft = repo.add(build_survey(USER_ID, repo.questions))

    # Act & Assert
    with pytest.raises(ValidationError):
        manager.complete_survey(draft.survey_id, USER_ID)
    assert repo.surveys[draft.survey_id].status == SurveyStatus.DRAFT
    assert stub.calls == []


def test_complete_survey_when_already_completed_then_raises_without_evaluating() -> (
    None
):
    # Arrange
    manager, repo, stub = _make_manager()
    closed = repo.add(
        build_survey(USER_ID, repo.questions, status=SurveyStatus.COMPLETED)
    )

    # Act & Assert
    with pytest.raises(InvalidStateError):
        manager.complete_survey(closed.survey_id, USER_ID)
    assert stub.calls == []


def test_complete_survey_when_closed_concurrently_then_raises_invalid_state() -> None:
    # Arrange
    manager, repo, stub = _make_manager()
    draft = _answered_draft(repo, USER_ID)
    repo.simulate_concurrent_close = True

    # Act & Assert
    with pytest.raises(InvalidStateError):
        manager.complete_survey(draft.survey_id, USER_ID)
    assert stub.calls == []


def test_complete_survey_when_survey_of_other_user_then_raises_not_found() -> None:
    # Arrange
    manager, repo, stub = _make_manager()
    foreign = _answered_draft(repo, OTHER_USER_ID)

    # Act & Assert
    with pytest.raises(NotFoundError):
        manager.complete_survey(foreign.survey_id, USER_ID)
    assert repo.surveys[foreign.survey_id].status == SurveyStatus.DRAFT
    assert stub.calls == []


def test_complete_survey_when_evaluation_provisional_then_returns_error_br06() -> None:
    # Arrange
    stub = StubCategorizationService(FinancialCategory.UNDER_EVALUATION)
    manager, repo, _ = _make_manager(stub=stub)
    draft = _answered_draft(repo, USER_ID)

    # Act
    result = manager.complete_survey(draft.survey_id, USER_ID)

    # Assert (CT-09: la API responde 200 con evaluationStatus = ERROR)
    assert result.assigned_category == FinancialCategory.UNDER_EVALUATION
    assert result.evaluation_status == EvaluationStatus.ERROR
    assert result.total_score is None
    assert repo.surveys[draft.survey_id].status == SurveyStatus.COMPLETED


def test_complete_survey_when_double_failure_then_propagates_and_stays_completed() -> (
    None
):
    # Arrange
    stub = StubCategorizationService(error=EvaluationPersistenceError("doble falla"))
    manager, repo, _ = _make_manager(stub=stub)
    draft = _answered_draft(repo, USER_ID)

    # Act & Assert (CT-09: la API responde 503; la encuesta no se reabre)
    with pytest.raises(EvaluationPersistenceError):
        manager.complete_survey(draft.survey_id, USER_ID)
    assert repo.surveys[draft.survey_id].status == SurveyStatus.COMPLETED
