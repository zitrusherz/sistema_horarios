from __future__ import annotations

from typing import List, Dict,  Tuple
from django.db import transaction
from data.repositories.base import BaseRepository
from data.models import StgOferta


class StagingRepository(BaseRepository):
    """
    Repository para carga ETL de datos staging.

    Asume tabla con constraint UNIQUE en columnas de deduplicación.
    Si no existe el constraint, deduplicación será menos eficiente.
    """

    # Columnas para detección de duplicados
    DEFAULT_DEDUP_COLUMNS = [
        "periodo_codigo", "plan", "seccion", "horario_raw",
        "docente_raw", "carrera", "sede"
    ]

    model = StgOferta
    @transaction.atomic
    def bulk_insert_deduplicado(
            self,
            registros: List[Dict],
            batch_size: int = 1000
    ) -> Tuple[int, int]:
        """
        Inserta registros omitiendo duplicados.

        IMPORTANTE: Requiere constraint UNIQUE en tabla para eficiencia.

        Args:
            registros: Dicts con datos a insertar
            batch_size: Tamaño de lote

        Returns:
            (insertados, duplicados_omitidos)

        Complejidad: O(n/batch_size) queries de inserción
        """
        if not registros:
            return 0, 0

        count_antes = self.count()

        objetos = [self.model(**r) for r in registros]
        self.model.objects.bulk_create(
            objetos,
            batch_size=batch_size,
            ignore_conflicts=True  # Requiere UNIQUE constraint
        )

        count_despues = self.count()
        insertados = count_despues - count_antes
        duplicados = len(registros) - insertados

        return insertados, duplicados

    @transaction.atomic
    def limpiar_por_periodo(self, periodo: str) -> int:
        """Elimina registros de un periodo"""
        deleted, _ = self.model.objects.filter(
            periodo_codigo=periodo
        ).delete()
        return deleted

    def contar_por_periodo(self, periodo: str) -> int:
        """Cuenta registros en staging para un periodo"""
        return self.model.objects.filter(periodo_codigo=periodo).count()

    # Método peligroso - comentado, descomenta solo si realmente lo necesitas
    # @transaction.atomic
    # def limpiar_todo(self) -> int:
    #     """PELIGRO: Elimina TODO staging"""
    #     deleted, _ = self.model.objects.all().delete()
    #     return deleted