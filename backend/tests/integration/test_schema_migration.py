"""Integración SCRUM-24: conexión y migración Alembic contra PostgreSQL.

Cubre los criterios 1, 2 y 3: conexión del backend, `upgrade head` crea las
6 tablas y el índice único parcial de borrador, y `downgrade base` las elimina.
"""

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.engine import make_url

from alembic import command
from src.core.database import engine as app_engine
from src.core.database import get_db
from tests.integration.conftest import alembic_config

pytestmark = pytest.mark.integration

PROJECT_TABLES = {
    "client",
    "question",
    "question_option",
    "survey",
    "answer",
    "financial_profile",
}
DRAFT_INDEX = "uq_survey_single_draft_per_client"


def _project_tables(engine: Engine) -> set[str]:
    return PROJECT_TABLES & set(inspect(engine).get_table_names())


def test_get_db_when_running_a_query_then_backend_uses_postgresql(
    pg_url: str,
) -> None:
    # Arrange: el motor de la aplicación debe apuntar a la base de pruebas.
    expected = make_url(pg_url)
    assert app_engine.url.database == expected.database
    assert app_engine.url.host == expected.host
    session_generator = get_db()
    session = next(session_generator)

    # Act
    try:
        result = session.execute(text("SELECT 1")).scalar_one()
        dialect = session.get_bind().dialect.name
    finally:
        session_generator.close()

    # Assert
    assert result == 1
    assert dialect == "postgresql"


def test_upgrade_when_database_is_empty_then_creates_six_tables(
    empty_engine: Engine,
) -> None:
    # Arrange: base sin ninguna tabla del proyecto.
    assert _project_tables(empty_engine) == set()

    # Act
    command.upgrade(alembic_config(), "head")

    # Assert
    assert _project_tables(empty_engine) == PROJECT_TABLES


def test_upgrade_when_applied_then_creates_partial_unique_draft_index(
    empty_engine: Engine,
) -> None:
    # Arrange: base vacía; el índice no puede existir todavía.
    assert _project_tables(empty_engine) == set()

    # Act
    command.upgrade(alembic_config(), "head")

    # Assert: único, sobre client_id y limitado a las filas en DRAFT (BR-02).
    with empty_engine.connect() as connection:
        definition = connection.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname = :name"),
            {"name": DRAFT_INDEX},
        ).scalar_one()
    assert "UNIQUE" in definition
    assert "(client_id)" in definition
    assert "DRAFT" in definition


def test_downgrade_when_applied_after_upgrade_then_removes_all_tables(
    migrated_engine: Engine,
) -> None:
    # Arrange: esquema completo creado por la migración.
    assert _project_tables(migrated_engine) == PROJECT_TABLES

    # Act
    command.downgrade(alembic_config(), "base")

    # Assert
    assert _project_tables(migrated_engine) == set()
