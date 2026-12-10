"""Unitarias SCRUM-24: el guardián rechaza bases que no son de pruebas."""

import pytest

from tests.db_safety import UnsafeTestDatabaseError, assert_safe_test_database


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://app:app@127.0.0.1:5432/asesor_test",
        "postgresql+psycopg://app:app@localhost:5433/asesor_financiero_local",
    ],
)
def test_assert_safe_test_database_when_name_is_test_or_local_then_accepts_it(
    url: str,
) -> None:
    # Arrange: bases de pruebas o locales (perfil local-db).
    # Act / Assert: no lanza ninguna excepción.
    assert_safe_test_database(url)


def test_assert_safe_test_database_when_name_is_team_database_then_rejects_it() -> None:
    # Arrange: la base compartida del equipo, que nunca debe borrarse.
    url = "postgresql+psycopg://user:secret@db.example.org:5432/g1-team-5-db"

    # Act
    with pytest.raises(UnsafeTestDatabaseError) as error:
        assert_safe_test_database(url)

    # Assert: el mensaje explica el motivo y no filtra la contraseña.
    assert "g1-team-5-db" in str(error.value)
    assert "secret" not in str(error.value)
