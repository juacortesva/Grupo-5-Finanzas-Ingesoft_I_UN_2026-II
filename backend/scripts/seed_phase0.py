"""Semilla idempotente de Fase 0 (Walking Skeleton).

NOTA IMPORTANTE: Los clientes de prueba (`dev-user-1`, `dev-user-2`) y el
catálogo de preguntas, opciones, pesos y puntajes incluidos en este script son
DATOS FICTICIOS / PROVISIONALES DE FASE 0, diseñados para validar el flujo
extremo a extremo (CONSERVATIVE <= 50.00, MODERATE <= 80.00, AGGRESSIVE > 80.00)
y pendientes de calibración definitiva por producto/finanzas.
"""

import sys
from decimal import Decimal
from pathlib import Path
from uuid import UUID

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from src.core.config import settings  # noqa: E402
from src.core.database import SessionLocal  # noqa: E402
from src.core.models import ClientModel  # noqa: E402
from src.survey.models import QuestionModel, QuestionOptionModel  # noqa: E402

# Catálogo ficticio/provisional de Fase 0 con las 10 preguntas de BR-01,
# calibrado para umbrales 50.00 / 80.00. Cada pregunta pesa 0.20 y alterna dos
# escalas de opciones: impares (A) 15/30/45 y pares (B) 15/35/50, de modo que
# el puntaje total conserva el rango de la calibración original de 2 preguntas:
# - Todas opción 1                 -> 0.20 x (5x15 + 5x15) = 30.00 (CONSERVATIVE)
# - A opción 1 + B opción 2        -> 0.20 x (5x15 + 5x35) = 50.00 (CONSERVATIVE,
#   borde BR-05)
# - Todas opción 2                 -> 0.20 x (5x30 + 5x35) = 65.00 (MODERATE)
# - A opción 2 + B opción 3        -> 0.20 x (5x30 + 5x50) = 80.00 (MODERATE,
#   borde BR-05)
# - Todas opción 3                 -> 0.20 x (5x45 + 5x50) = 95.00 (AGGRESSIVE)
# El contenido de las preguntas no pretende ser un instrumento validado de perfil
# de riesgo; solo cubre la cantidad de preguntas que exige BR-01.
_QUESTION_WEIGHT = Decimal("0.20")
_SCALE_A = (Decimal("15.00"), Decimal("30.00"), Decimal("45.00"))
_SCALE_B = (Decimal("15.00"), Decimal("35.00"), Decimal("50.00"))

_QUESTION_TEXTS: list[tuple[str, tuple[str, str, str]]] = [
    (
        "¿Qué porcentaje de tus ingresos mensuales ahorras actualmente?",
        ("Menos del 10%", "Entre 10% y 25%", "Más del 25%"),
    ),
    (
        "¿Cómo reaccionarías ante una caída del 15% en tus inversiones?",
        (
            "Vendería todo de inmediato",
            "Esperaría a que se recupere",
            "Invertiría más aprovechando el precio",
        ),
    ),
    (
        "¿Cuántos meses de gastos cubre tu fondo de emergencia?",
        ("Menos de 1 mes", "Entre 1 y 6 meses", "Más de 6 meses"),
    ),
    (
        "¿En cuánto tiempo planeas usar el dinero que inviertas?",
        ("Menos de 1 año", "Entre 1 y 5 años", "Más de 5 años"),
    ),
    (
        "¿Qué proporción de tus ingresos destinas al pago de deudas?",
        ("Más del 40%", "Entre 15% y 40%", "Menos del 15%"),
    ),
    (
        "¿Cuál es tu principal objetivo al invertir?",
        (
            "Proteger mi capital",
            "Crecer de forma equilibrada",
            "Maximizar la rentabilidad",
        ),
    ),
    (
        "¿Qué tan estables son tus ingresos mensuales?",
        ("Muy variables", "Algo variables", "Muy estables"),
    ),
    (
        "¿Qué experiencia tienes con productos de inversión?",
        (
            "Ninguna",
            "He usado CDT o fondos",
            "He invertido en acciones u otros activos de riesgo",
        ),
    ),
    (
        "¿Cuántas personas dependen económicamente de ti?",
        ("Tres o más", "Una o dos", "Ninguna"),
    ),
    (
        "¿Qué pérdida temporal máxima tolerarías en un año?",
        ("Ninguna", "Hasta un 10%", "Más de un 10%"),
    ),
]

PROVISIONAL_QUESTIONS_CATALOG: list[
    tuple[int, str, Decimal, int, bool, list[tuple[int, str, Decimal]]]
] = [
    (
        position,
        text_q,
        _QUESTION_WEIGHT,
        position,
        True,
        [
            (opt_num, opt_text, opt_val)
            for opt_num, (opt_text, opt_val) in enumerate(
                zip(
                    option_texts,
                    _SCALE_A if position % 2 == 1 else _SCALE_B,
                    strict=True,
                ),
                start=1,
            )
        ],
    )
    for position, (text_q, option_texts) in enumerate(_QUESTION_TEXTS, start=1)
]


def seed_database(db: Session, *, commit: bool = True) -> None:
    """Siembra clientes dev y catálogo provisional de preguntas/opciones."""
    _seed_clients(db)
    _seed_questions(db)
    if commit:
        db.commit()
    else:
        db.flush()


def _seed_clients(db: Session) -> None:
    dev_clients = [
        (UUID(settings.dev_user_1_id), "dev-user-1@asesor.local"),
        (UUID(settings.dev_user_2_id), "dev-user-2@asesor.local"),
    ]
    for client_id, email in dev_clients:
        exists = db.execute(
            select(ClientModel).where(ClientModel.client_id == client_id)
        ).scalar_one_or_none()
        if exists is None:
            db.add(ClientModel(client_id=client_id, email=email))


def _seed_questions(db: Session) -> None:
    for (
        q_id,
        text_q,
        weight,
        order,
        required,
        options,
    ) in PROVISIONAL_QUESTIONS_CATALOG:
        question = db.execute(
            select(QuestionModel).where(QuestionModel.question_id == q_id)
        ).scalar_one_or_none()
        if question is None:
            question = QuestionModel(
                question_id=q_id,
                text=text_q,
                weight=weight,
                display_order=order,
                is_required=required,
                is_active=True,
            )
            for opt_num, opt_text, opt_val in options:
                question.options.append(
                    QuestionOptionModel(
                        option_number=opt_num,
                        text=opt_text,
                        value=opt_val,
                    )
                )
            db.add(question)
            continue

        question.text = text_q
        question.weight = weight
        question.display_order = order
        question.is_required = required
        question.is_active = True
        existing_opts = {opt.option_number: opt for opt in question.options}
        for opt_num, opt_text, opt_val in options:
            if opt_num in existing_opts:
                existing_opts[opt_num].text = opt_text
                existing_opts[opt_num].value = opt_val
            else:
                question.options.append(
                    QuestionOptionModel(
                        option_number=opt_num,
                        text=opt_text,
                        value=opt_val,
                    )
                )


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_database(session)
    print("Semilla provisional de Fase 0 ejecutada correctamente.")
