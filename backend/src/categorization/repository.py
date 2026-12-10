from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.categorization.enums import EvaluationStatus, FinancialCategory
from src.categorization.models import FinancialProfileModel
from src.categorization.schemas import FinancialProfile, ProfileEvaluation


class ProfileRepository(Protocol):
    """Contrato de persistencia para el perfil financiero vigente (CT-12)."""

    def save_category(
        self, user_id: UUID, evaluation: ProfileEvaluation
    ) -> FinancialProfile:
        """Inserta o actualiza el perfil único vigente del cliente."""

    def find_by_user_id(self, user_id: UUID) -> FinancialProfile | None:
        """Recupera el perfil financiero vigente del cliente autenticado."""


class SqlAlchemyProfileRepository:
    """Implementación SQLAlchemy del repositorio de perfiles financieros."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def save_category(
        self, user_id: UUID, evaluation: ProfileEvaluation
    ) -> FinancialProfile:
        """Ejecuta upsert por client_id sobre financial_profile (BR-04, BR-06).

        Ante cualquier fallo de persistencia hace rollback antes de relanzar el
        error, para que CT-10 pueda guardar el perfil provisional en la misma
        sesión (Escenario 3 de REQ-01).

        Args:
            user_id: Cliente autenticado dueño del perfil.
            evaluation: Resultado definitivo o provisional coherente con BR-06.

        Returns:
            El perfil vigente tal como quedó persistido.

        Raises:
            SQLAlchemyError: Violación de integridad (BR-06, claves foráneas) o
                fallo de conexión; el perfil previo queda sin cambios.
        """
        try:
            record = self._upsert(user_id, evaluation)
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()
            raise
        self._db.refresh(record)
        return self._to_domain(record)

    def _upsert(
        self, user_id: UUID, evaluation: ProfileEvaluation
    ) -> FinancialProfileModel:
        """Crea o actualiza en la sesión la fila única del cliente (sin commit)."""
        record = self._db.execute(
            select(FinancialProfileModel).where(
                FinancialProfileModel.client_id == user_id
            )
        ).scalar_one_or_none()
        if record is None:
            record = FinancialProfileModel(client_id=user_id)
            self._db.add(record)
        record.survey_id = evaluation.survey_id
        record.assigned_category = evaluation.assigned_category.value
        record.evaluation_status = evaluation.evaluation_status.value
        record.total_score = evaluation.total_score
        record.assigned_at = datetime.now(UTC)
        return record

    def find_by_user_id(self, user_id: UUID) -> FinancialProfile | None:
        """Recupera el perfil vigente filtrando por client_id == user_id."""
        record = self._db.execute(
            select(FinancialProfileModel).where(
                FinancialProfileModel.client_id == user_id
            )
        ).scalar_one_or_none()
        if record is None:
            return None
        return self._to_domain(record)

    def _to_domain(self, record: FinancialProfileModel) -> FinancialProfile:
        return FinancialProfile(
            profile_id=record.profile_id,
            user_id=record.client_id,
            survey_id=record.survey_id,
            assigned_category=FinancialCategory(record.assigned_category),
            evaluation_status=EvaluationStatus(record.evaluation_status),
            total_score=record.total_score,
            assigned_at=record.assigned_at,
        )
