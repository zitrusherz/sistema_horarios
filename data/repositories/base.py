from typing import Optional, List, Type
from django.db import models, transaction
from core.exceptions import RepositoryError, EntityNotFoundError


class BaseRepository:
    """Repository base con operaciones comunes"""
    model: Type[models.Model] = None

    def __init__(self):
        if self.model is None:
            raise NotImplementedError("Subclases deben definir 'model'")

    # ===== LECTURA =====


    def get_by_id(self, pk: int) -> models.Model:
        """Obtiene entidad por PK o lanza EntityNotFoundError"""
        try:
            return self.model.objects.get(pk=pk)
        except self.model.DoesNotExist as e:
            raise EntityNotFoundError(
                f"{self.model.__name__} con pk={pk} no existe"
            ) from e

    def get_by_id_or_none(self, pk: int) -> Optional[models.Model]:
        """Obtiene entidad por PK o retorna None"""
        try:
            return self.model.objects.get(pk=pk)
        except self.model.DoesNotExist:
            return None

    def exists(self, **filters) -> bool:
        """Verifica existencia de entidad con filtros"""
        return self.model.objects.filter(**filters).exists()

    def count(self, **filters) -> int:
        """Cuenta entidades que cumplen filtros"""
        return self.model.objects.filter(**filters).count()

    # ===== ESCRITURA MASIVA =====

    def bulk_create(
            self,
            entities: List[models.Model],
            batch_size: int = 1000,
            ignore_conflicts: bool = False
    ) -> List[models.Model]:
        """Crea múltiples entidades eficientemente"""
        if not entities:
            return []

        if batch_size < 1:
            raise ValueError("batch_size debe ser al menos 1")

        try:
            with transaction.atomic():
                return self.model.objects.bulk_create(
                    entities,
                    batch_size=batch_size,
                    ignore_conflicts=ignore_conflicts
                )
        except Exception as e:
            raise RepositoryError(
                f"Error en bulk_create de {self.model.__name__}: {str(e)}"
            ) from e

    def bulk_update(
            self,
            entities: List[models.Model],
            fields: List[str],
            batch_size: int = 1000
    ) -> None:
        """Actualiza múltiples entidades eficientemente"""
        if not entities or not fields:
            return

        try:
            with transaction.atomic():
                self.model.objects.bulk_update(
                    entities,
                    fields,
                    batch_size=batch_size
                )
        except Exception as e:
            raise RepositoryError(
                f"Error en bulk_update de {self.model.__name__}: {str(e)}"
            ) from e