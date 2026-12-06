"""Pruebas unitarias de las validaciones defensivas de `ScoringEngine` (CT-11)."""

from decimal import Decimal
from typing import Any

import pytest

from src.categorization.engine import ScoringEngine
from src.categorization.schemas import ScoredAnswerDTO
from src.core.exceptions import InvalidInputError


@pytest.mark.parametrize(
    ("conservative", "moderate"),
    [(Decimal("80.00"), Decimal("50.00")), (Decimal("50.00"), Decimal("50.00"))],
    ids=["umbrales_invertidos", "umbrales_iguales"],
)
def test_init_when_thresholds_not_ascending_then_raises_value_error(
    conservative: Decimal, moderate: Decimal
) -> None:
    # Act & Assert
    with pytest.raises(ValueError):
        ScoringEngine(conservative_threshold=conservative, moderate_threshold=moderate)


def test_calculate_score_when_value_is_not_decimal_then_raises_invalid_input() -> None:
    # Arrange (model_construct salta la conversión de Pydantic, como un float colado)
    engine = ScoringEngine()
    float_value: Any = 10.5
    answers = [
        ScoredAnswerDTO.model_construct(
            question_id=1, option_value=float_value, weight=Decimal("1")
        )
    ]

    # Act & Assert (ADR-0001: nunca se calcula con float)
    with pytest.raises(InvalidInputError):
        engine.calculate_score(answers)


@pytest.mark.parametrize("score", [Decimal("-0.01"), 50.0], ids=["negativo", "float"])
def test_determine_category_when_score_invalid_then_raises_invalid_input(
    score: Decimal,
) -> None:
    # Arrange
    engine = ScoringEngine()

    # Act & Assert
    with pytest.raises(InvalidInputError):
        engine.determine_category(score)
