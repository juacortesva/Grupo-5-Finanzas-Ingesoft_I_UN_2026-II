"""Integración SCRUM-24: la semilla de Fase 0 es idempotente (criterio 4)."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from scripts.seed_phase0 import seed_database
from src.core.models import ClientModel
from src.survey.models import QuestionModel, QuestionOptionModel
from tests.seed_helpers import SEEDED_OPTION_COUNT, SEEDED_QUESTION_IDS

pytestmark = pytest.mark.integration


def _catalog_counts(session: Session) -> tuple[int, int, int]:
    """Cuenta (clientes, preguntas, opciones) realmente persistidos."""
    return (
        session.scalar(select(func.count()).select_from(ClientModel)) or 0,
        session.scalar(select(func.count()).select_from(QuestionModel)) or 0,
        session.scalar(select(func.count()).select_from(QuestionOptionModel)) or 0,
    )


def test_seed_database_when_run_twice_then_does_not_duplicate_rows(
    migrated_session: Session,
) -> None:
    # Arrange: la migración ya ejecutó la semilla una vez (2 clientes, 10 preguntas
    # de BR-01 y 30 opciones del catálogo provisional de Fase 0).
    counts_after_migration = _catalog_counts(migrated_session)
    assert counts_after_migration == (
        2,
        len(SEEDED_QUESTION_IDS),
        SEEDED_OPTION_COUNT,
    )
    assert counts_after_migration == (2, 10, 30)

    # Act: dos ejecuciones adicionales de la semilla.
    seed_database(migrated_session)
    seed_database(migrated_session)

    # Assert: el estado persistido no cambia.
    assert _catalog_counts(migrated_session) == counts_after_migration
