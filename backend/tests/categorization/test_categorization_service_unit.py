"""Pruebas unitarias de `CategorizationService` con dobles en memoria (CT-10).

Cubren el camino feliz, la validación defensiva, cada fila de la tabla de fallos
de CT-10 (BR-06) y la regla de logs sin PII (ADR-0006), sin base de datos.
"""

import logging
from decimal import Decimal
from uuid import uuid4

import pytest

from src.categorization.engine import ScoringEngine
from src.categorization.enums import EvaluationStatus, FinancialCategory
from src.categorization.schemas import ScoredAnswerDTO
from src.categorization.service import CategorizationService
from src.core.exceptions import EvaluationPersistenceError, InvalidInputError
from tests.doubles.categorization_doubles import (
    EngineStep,
    FailingScoringEngine,
    InMemoryProfileRepository,
)

USER_ID = uuid4()
SURVEY_ID = uuid4()
ANSWERS = [
    ScoredAnswerDTO(question_id=1, option_value=Decimal("30.00"), weight=Decimal("1")),
    ScoredAnswerDTO(question_id=2, option_value=Decimal("35.00"), weight=Decimal("1")),
]


def test_evaluate_profile_when_valid_answers_then_saves_definitive_category() -> None:
    # Arrange
    repo = InMemoryProfileRepository()
    service = CategorizationService(ScoringEngine(), repo)

    # Act
    result = service.evaluate_profile(USER_ID, SURVEY_ID, ANSWERS)

    # Assert (65.00 con umbrales provisionales 50/80 -> MODERATE)
    assert result.assigned_category == FinancialCategory.MODERATE
    assert result.evaluation_status == EvaluationStatus.COMPLETED
    assert result.total_score == Decimal("65.00")
    profile = repo.find_by_user_id(USER_ID)
    assert profile is not None
    assert profile.survey_id == SURVEY_ID
    assert profile.total_score == Decimal("65.00")


def test_evaluate_profile_when_answers_empty_then_raises_without_saving() -> None:
    # Arrange
    repo = InMemoryProfileRepository()
    service = CategorizationService(ScoringEngine(), repo)

    # Act & Assert
    with pytest.raises(InvalidInputError):
        service.evaluate_profile(USER_ID, SURVEY_ID, [])
    assert repo.received == []


# ------------------------------------------------- Tolerancia a fallos (BR-06)


@pytest.mark.parametrize("fail_on", ["calculate_score", "determine_category"])
def test_evaluate_profile_when_engine_fails_then_saves_provisional_br06(
    fail_on: EngineStep,
) -> None:
    # Arrange
    repo = InMemoryProfileRepository()
    service = CategorizationService(FailingScoringEngine(fail_on), repo)

    # Act
    result = service.evaluate_profile(USER_ID, SURVEY_ID, ANSWERS)

    # Assert (ERROR <=> UNDER_EVALUATION <=> totalScore = null)
    assert result.assigned_category == FinancialCategory.UNDER_EVALUATION
    assert result.evaluation_status == EvaluationStatus.ERROR
    assert result.total_score is None
    profile = repo.find_by_user_id(USER_ID)
    assert profile is not None
    assert profile.assigned_category == FinancialCategory.UNDER_EVALUATION
    assert profile.total_score is None


def test_evaluate_profile_when_definitive_save_fails_then_saves_provisional() -> None:
    # Arrange
    repo = InMemoryProfileRepository(fail_definitive=True)
    service = CategorizationService(ScoringEngine(), repo)

    # Act
    result = service.evaluate_profile(USER_ID, SURVEY_ID, ANSWERS)

    # Assert (se intentó el definitivo y luego se guardó el provisional)
    assert [e.evaluation_status for e in repo.received] == [
        EvaluationStatus.COMPLETED,
        EvaluationStatus.ERROR,
    ]
    assert result.assigned_category == FinancialCategory.UNDER_EVALUATION
    assert result.total_score is None
    profile = repo.find_by_user_id(USER_ID)
    assert profile is not None
    assert profile.evaluation_status == EvaluationStatus.ERROR


def test_evaluate_profile_when_double_failure_then_raises_persistence_error() -> None:
    # Arrange
    repo = InMemoryProfileRepository(fail_definitive=True, fail_provisional=True)
    service = CategorizationService(ScoringEngine(), repo)

    # Act & Assert
    with pytest.raises(EvaluationPersistenceError):
        service.evaluate_profile(USER_ID, SURVEY_ID, ANSWERS)
    assert repo.find_by_user_id(USER_ID) is None


def test_evaluate_profile_when_fails_then_logs_without_pii_or_scores(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    service = CategorizationService(FailingScoringEngine(), InMemoryProfileRepository())

    # Act
    with caplog.at_level(logging.ERROR):
        service.evaluate_profile(USER_ID, SURVEY_ID, ANSWERS)

    # Assert (ADR-0006: ni user_id, ni respuestas, ni puntajes en el log)
    assert caplog.records
    logged = " ".join(str(vars(record)) for record in caplog.records)
    for forbidden in (str(USER_ID), "30.00", "35.00", "65.00"):
        assert forbidden not in logged
