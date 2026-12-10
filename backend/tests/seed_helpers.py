"""Utilidades de prueba ligadas al catálogo sembrado por `seed_phase0`.

Evita que cada prueba repita el número de preguntas activas (`BR-01`) y la
secuencia de respuestas necesaria para cerrar una encuesta.
"""

from fastapi.testclient import TestClient

from scripts.seed_phase0 import PROVISIONAL_QUESTIONS_CATALOG

SEEDED_QUESTION_IDS: list[int] = [q[0] for q in PROVISIONAL_QUESTIONS_CATALOG]
SEEDED_OPTION_COUNT: int = sum(len(q[5]) for q in PROVISIONAL_QUESTIONS_CATALOG)


def answer_all_questions(
    client: TestClient,
    survey_id: str,
    headers: dict[str, str],
    selected_option: int,
    *,
    skip: tuple[int, ...] = (),
) -> None:
    """Responde con `selected_option` cada pregunta sembrada salvo las de `skip`."""
    for question_id in SEEDED_QUESTION_IDS:
        if question_id in skip:
            continue
        response = client.put(
            f"/api/surveys/{survey_id}/answers",
            headers=headers,
            json={"questionId": question_id, "selectedOption": selected_option},
        )
        assert response.status_code == 204, response.text
