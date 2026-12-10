"""Protección contra pruebas destructivas sobre bases de datos reales.

Las fixtures de prueba ejecutan `drop_all` sobre la base que indique
`TEST_DATABASE_URL`. Este módulo rechaza cualquier base cuyo nombre no indique
que es de pruebas o local, para no borrar nunca `g1-team-5-db` por un error de
configuración (SCRUM-24).
"""

from sqlalchemy.engine import make_url

SAFE_NAME_MARKERS = ("test", "local")


class UnsafeTestDatabaseError(RuntimeError):
    """La URL de pruebas apunta a una base que no parece de pruebas."""


def assert_safe_test_database(url: str) -> None:
    """Valida que el nombre de la base contenga `test` o `local`.

    Args:
        url: URL SQLAlchemy definida en `TEST_DATABASE_URL`.

    Raises:
        UnsafeTestDatabaseError: Si el nombre no contiene ninguna marca segura.
    """
    database = (make_url(url).database or "").lower()
    if any(marker in database for marker in SAFE_NAME_MARKERS):
        return
    raise UnsafeTestDatabaseError(
        f"TEST_DATABASE_URL apunta a '{database}', que no parece una base de "
        "pruebas. Las pruebas borran todas las tablas: usa una base cuyo "
        "nombre contenga 'test' o 'local' (nunca g1-team-5-db)."
    )
