"""Dobles del Módulo Categorization.

- `InMemoryProfileRepository` (fake): cumple el `Protocol` `ProfileRepository`
  (CT-12) con upsert por `user_id` en un diccionario (BR-04). Puede fallar a
  propósito en el guardado definitivo, en el provisional o en ambos (BR-06).
- `FailingScoringEngine` (stub): motor que lanza un error técnico en
  `calculate_score` o en `determine_category` (CT-10, Escenario 3).
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from src.categorization.engine import ScoringEngine
from src.categorization.enums import EvaluationStatus, FinancialCategory
from src.categorization.schemas import (
    FinancialProfile,
    ProfileEvaluation,
    ScoredAnswerDTO,
)

EngineStep = Literal["calculate_score", "determine_category"]


class InMemoryProfileRepository:
    """Fake de `ProfileRepository` con fallas configurables por tipo de guardado."""

    def __init__(
        self, fail_definitive: bool = False, fail_provisional: bool = False
    ) -> None:
        self.profiles: dict[UUID, FinancialProfile] = {}
        self.received: list[ProfileEvaluation] = []
        self._fail_definitive = fail_definitive
        self._fail_provisional = fail_provisional

    def save_category(
        self, user_id: UUID, evaluation: ProfileEvaluation
    ) -> FinancialProfile:
        self.received.append(evaluation)
        is_definitive = evaluation.evaluation_status == EvaluationStatus.COMPLETED
        if is_definitive and self._fail_definitive:
            raise RuntimeError("Falla simulada en guardado definitivo")
        if not is_definitive and self._fail_provisional:
            raise RuntimeError("Falla simulada en guardado provisional")

        profile = FinancialProfile(
            profile_id=uuid4(),
            user_id=user_id,
            survey_id=evaluation.survey_id,
            assigned_category=evaluation.assigned_category,
            evaluation_status=evaluation.evaluation_status,
            total_score=evaluation.total_score,
            assigned_at=datetime.now(UTC),
        )
        self.profiles[user_id] = profile  # Upsert: un perfil vigente (BR-04).
        return profile

    def find_by_user_id(self, user_id: UUID) -> FinancialProfile | None:
        return self.profiles.get(user_id)


class FailingScoringEngine(ScoringEngine):
    """Motor que falla en el paso indicado para simular el Escenario 3 (BR-06)."""

    def __init__(self, fail_on: EngineStep = "calculate_score") -> None:
        super().__init__()
        self._fail_on = fail_on

    def calculate_score(self, answers: list[ScoredAnswerDTO]) -> Decimal:
        if self._fail_on == "calculate_score":
            raise RuntimeError("Falla simulada en calculate_score")
        return super().calculate_score(answers)

    def determine_category(self, score: Decimal) -> FinancialCategory:
        if self._fail_on == "determine_category":
            raise RuntimeError("Falla simulada en determine_category")
        return super().determine_category(score)
