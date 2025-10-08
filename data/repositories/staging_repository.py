from typing import List, Set
import pandas as pd
from django.db import connection
from data.repositories.base import BaseRepository


class StagingRepository(BaseRepository):
    """Repository para operaciones en tabla staging"""

    DEDUP_COLUMNS = [
        "periodo_codigo", "plan", "seccion", "horario_raw",
        "docente_raw", "carrera", "sede"
    ]

    def get_existing_keys(self, periodo: str) -> Set[tuple]:
        """Retorna set de tuplas con claves existentes en staging"""
        with connection.cursor() as cursor:
            placeholders = ', '.join(['%s'] * len(self.DEDUP_COLUMNS))
            query = f"""
                SELECT {', '.join(self.DEDUP_COLUMNS)} 
                FROM stg_oferta 
                WHERE periodo_codigo = %s
            """

            cursor.execute(query, [periodo])
            return set(cursor.fetchall())

    def bulk_insert(self, dataframe: pd.DataFrame, chunk_size: int = 5000) -> int:
        """Inserta datos en chunks y retorna número de filas insertadas"""
        total_insertadas = 0

        # Convertir DataFrame a lista de tuplas
        columns = list(dataframe.columns)
        data_tuples = [tuple(row) for row in dataframe.values]

        # Insertar en chunks
        for i in range(0, len(data_tuples), chunk_size):
            chunk = data_tuples[i:i + chunk_size]

            with connection.cursor() as cursor:
                placeholders = ', '.join(['%s'] * len(columns))
                values_placeholders = ', '.join([f'({placeholders})' for _ in chunk])

                query = f"""
                    INSERT INTO stg_oferta ({', '.join(columns)}) 
                    VALUES {values_placeholders}
                """

                # Aplanar la lista de tuplas para el execute
                flat_values = [item for sublist in chunk for item in sublist]
                cursor.execute(query, flat_values)
                total_insertadas += cursor.rowcount

        return total_insertadas
