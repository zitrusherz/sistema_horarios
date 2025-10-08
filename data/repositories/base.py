from typing import TypeVar, Generic, Optional, List, Dict, Any, Type
from django.db import models, transaction
from django.db.models import QuerySet, Prefetch
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned
from core.exceptions import RepositoryError, EntityNotFoundError

T = TypeVar('T', bound=models.Model)


class BaseRepository(Generic[T]):


    def __init__(self, model_class: Type[T]):
        """
        Args:
            model_class: La clase del modelo Django asociado
        """
        self.model = model_class

    # ============= OPERACIONES DE LECTURA =============

    def get_by_id(self, pk: int) -> Optional[T]:
        """
        Obtiene una entidad por su ID.

        Returns:
            La entidad o None si no existe
        """
        try:
            return self.model.objects.get(pk=pk)
        except ObjectDoesNotExist:
            return None

    def get_by_id_or_fail(self, pk: int) -> T:
        """
        Obtiene una entidad por ID o lanza excepción.

        Raises:
            EntityNotFoundError: Si la entidad no existe
        """
        entity = self.get_by_id(pk)
        if entity is None:
            raise EntityNotFoundError(
                f"{self.model.__name__} con id={pk} no encontrado"
            )
        return entity

    def get_by_field(self, field_name: str, value: Any) -> Optional[T]:
        """
        Obtiene una entidad por un campo específico.
        Útil para campos únicos como 'codigo', 'nombre', etc.
        """
        try:
            return self.model.objects.get(**{field_name: value})
        except ObjectDoesNotExist:
            return None
        except MultipleObjectsReturned:
            raise RepositoryError(
                f"Múltiples {self.model.__name__} con {field_name}={value}"
            )

    def exists(self, **filters) -> bool:
        """Verifica si existe al menos una entidad con los filtros dados"""
        return self.model.objects.filter(**filters).exists()

    def get_all(self) -> QuerySet[T]:
        """
        Obtiene todas las entidades.
        Retorna un QuerySet para permitir lazy loading y filtrado posterior.
        """
        return self.model.objects.all()

    def filter(self, **filters) -> QuerySet[T]:
        """
        Filtra entidades según criterios.

        Examples:
            repo.filter(activo=True, periodo_id=5)
            repo.filter(nombre__icontains='python')
        """
        return self.model.objects.filter(**filters)

    def filter_by_ids(self, ids: List[int]) -> QuerySet[T]:
        """Filtra por lista de IDs"""
        return self.model.objects.filter(pk__in=ids)

    def count(self, **filters) -> int:
        """Cuenta entidades que cumplen los filtros"""
        if filters:
            return self.model.objects.filter(**filters).count()
        return self.model.objects.count()

    # ============= OPERACIONES DE ESCRITURA =============

    def create(self, **fields) -> T:
        """
        Crea y guarda una nueva entidad.

        Returns:
            La entidad creada con su ID asignado
        """
        try:
            return self.model.objects.create(**fields)
        except Exception as e:
            raise RepositoryError(
                f"Error creando {self.model.__name__}: {str(e)}"
            )

    def update(self, entity: T, **fields) -> T:
        """
        Actualiza campos de una entidad existente.

        Args:
            entity: La entidad a actualizar
            **fields: Campos a actualizar

        Returns:
            La entidad actualizada
        """
        try:
            for field, value in fields.items():
                setattr(entity, field, value)
            entity.save()
            return entity
        except Exception as e:
            raise RepositoryError(
                f"Error actualizando {self.model.__name__}: {str(e)}"
            )

    def delete(self, entity: T) -> None:
        """Elimina una entidad"""
        try:
            entity.delete()
        except Exception as e:
            raise RepositoryError(
                f"Error eliminando {self.model.__name__}: {str(e)}"
            )

    def delete_by_id(self, pk: int) -> bool:
        """
        Elimina una entidad por ID.

        Returns:
            True si se eliminó, False si no existía
        """
        deleted, _ = self.model.objects.filter(pk=pk).delete()
        return deleted > 0

    def bulk_create(
            self,
            entities: List[Dict[str, Any]],
            batch_size: int = 1000,
            ignore_conflicts: bool = False
    ) -> List[T]:
        """
        Crea múltiples entidades de forma eficiente.

        Args:
            entities: Lista de dicts con campos de cada entidad
            batch_size: Tamaño de cada lote
            ignore_conflicts: Si True, ignora conflictos de unicidad

        Returns:
            Lista de entidades creadas
        """
        try:
            objs = [self.model(**data) for data in entities]
            return self.model.objects.bulk_create(
                objs,
                batch_size=batch_size,
                ignore_conflicts=ignore_conflicts
            )
        except Exception as e:
            raise RepositoryError(
                f"Error en bulk_create de {self.model.__name__}: {str(e)}"
            )

    def bulk_update(
            self,
            entities: List[T],
            fields: List[str],
            batch_size: int = 1000
    ) -> None:
        """
        Actualiza múltiples entidades de forma eficiente.

        Args:
            entities: Lista de entidades a actualizar
            fields: Lista de nombres de campos a actualizar
            batch_size: Tamaño de cada lote
        """
        try:
            self.model.objects.bulk_update(
                entities,
                fields,
                batch_size=batch_size
            )
        except Exception as e:
            raise RepositoryError(
                f"Error en bulk_update de {self.model.__name__}: {str(e)}"
            )

    # ============= OPERACIONES DE OPTIMIZACIÓN =============

    def with_select_related(self, *relations) -> QuerySet[T]:
        """
        Precarga relaciones ForeignKey en una sola query.

        Example:
            repo.with_select_related('carrera', 'sede')
        """
        return self.model.objects.select_related(*relations)

    def with_prefetch_related(self, *relations) -> QuerySet[T]:
        """
        Precarga relaciones ManyToMany o reverse ForeignKey.

        Example:
            repo.with_prefetch_related('horarios', 'plan_asignaturas')
        """
        return self.model.objects.prefetch_related(*relations)

    def with_custom_prefetch(self, prefetch: Prefetch) -> QuerySet[T]:
        """
        Permite prefetch personalizado con filtros.

        Example:
            prefetch = Prefetch(
                'horarios',
                queryset=HorarioSeccion.objects.filter(activo=True)
            )
            repo.with_custom_prefetch(prefetch)
        """
        return self.model.objects.prefetch_related(prefetch)

    # ============= TRANSACCIONES =============

    @transaction.atomic
    def create_with_transaction(self, **fields) -> T:
        """Crea una entidad dentro de una transacción"""
        return self.create(**fields)

    @transaction.atomic
    def update_with_transaction(self, entity: T, **fields) -> T:
        """Actualiza una entidad dentro de una transacción"""
        return self.update(entity, **fields)

    def save_point(self):
        """Crea un savepoint en la transacción actual"""
        return transaction.savepoint()

    def savepoint_commit(self, sid):
        """Confirma un savepoint"""
        transaction.savepoint_commit(sid)

    def savepoint_rollback(self, sid):
        """Revierte a un savepoint"""
        transaction.savepoint_rollback(sid)