"""Fixtures de integración contra el PostgreSQL de pruebas (SCRUM-24).

Estas pruebas necesitan el mismo motor que usa el proyecto (PostgreSQL), por lo
que se omiten si `TEST_DATABASE_URL` no apunta a uno. El esquema se construye
con la migración real de Alembic, no con `create_all`, para verificar la base
tal como queda en despliegue.
"""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from src.categorization import models as _categorization_models  # noqa: F401
from src.core import models as _core_models  # noqa: F401
from src.core.config import settings
from src.core.database import Base
from src.survey import models as _survey_models  # noqa: F401
from tests.db_safety import assert_safe_test_database

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    """Configuración de Alembic sin `alembic.ini` para no alterar el logging."""
    config = Config()
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    return config


def _reset_schema(engine: Engine) -> None:
    """Deja la base sin tablas del proyecto ni historial de Alembic."""
    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))


@pytest.fixture()
def pg_url() -> str:
    """URL del PostgreSQL de pruebas; omite la prueba si no está configurada."""
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url.startswith("postgresql"):
        pytest.skip("Requiere TEST_DATABASE_URL apuntando a un PostgreSQL de pruebas")
    assert_safe_test_database(url)
    return url


@pytest.fixture()
def empty_engine(
    pg_url: str, monkeypatch: pytest.MonkeyPatch
) -> Generator[Engine, None, None]:
    """Motor sobre una base vacía; Alembic migrará siempre esta base."""
    # env.py de Alembic lee settings.database_url: se fuerza a la base de pruebas.
    monkeypatch.setattr(settings, "database_url", pg_url)
    engine = create_engine(pg_url, pool_pre_ping=True)
    _reset_schema(engine)
    yield engine
    _reset_schema(engine)
    engine.dispose()


@pytest.fixture()
def migrated_engine(empty_engine: Engine) -> Engine:
    """Motor sobre el esquema creado por `alembic upgrade head` (con semilla)."""
    command.upgrade(alembic_config(), "head")
    return empty_engine


@pytest.fixture()
def migrated_session(migrated_engine: Engine) -> Generator[Session, None, None]:
    """Sesión sobre el esquema migrado."""
    factory = sessionmaker(bind=migrated_engine, autoflush=False)
    with factory() as session:
        yield session
