
from typing import Dict, List, Tuple
import logging
import numpy as np
from timeit import default_timer as timer
from datetime import timedelta
from django.db import transaction

from data.models import EstructuraHorario, ConflictoEstructura

logger = logging.getLogger(__name__)

# Importar versión optimizada
try:
    from data.etl.cy_overlap import all_pairs_overlap_any

    ENGINE = "Cython"
except ImportError:
    logger.warning("Cython no disponible, usando Numba")
    import numba


    @numba.njit
    def tiene_overlap(arr1, arr2):
        for i in range(len(arr1)):
            if arr1[i] & arr2[i]:
                return True
        return False


    def all_pairs_overlap_any(arrays):
        n = len(arrays)
        pairs = []
        for i in range(n):
            for j in range(i + 1, n):
                if tiene_overlap(arrays[i], arrays[j]):
                    pairs.append((i, j))
        return pairs


    # Warm-up JIT
    dummy = np.array([1, 2, 3], dtype=np.uint64)
    tiene_overlap(dummy, dummy)
    ENGINE = "Numba"


class ConflictCalculator:
    """
    Calcula conflictos entre estructuras de horarios usando operaciones bitwise.
    Optimizado con Cython/Numba para performance.
    """

    BYTES_PADDED = 680
    BATCH_SIZE = 10000

    def __init__(self):
        self.stats = {
            'estructuras': 0,
            'comparaciones': 0,
            'conflictos_detectados': 0,
            'conflictos_insertados': 0,
            'tiempo_carga': 0,
            'tiempo_preparacion': 0,
            'tiempo_calculo': 0,
            'tiempo_construccion_dict': 0,
            'tiempo_insercion': 0,
            'tiempo_total': 0,
            'engine': ENGINE
        }

    def calcular_todos(self, limpiar_existentes: bool = True, insertar_bd: bool = True) -> Dict[int, List[int]]:
        """
        Calcula conflictos para TODAS las estructuras.

        Args:
            limpiar_existentes: Si True, elimina conflictos previos antes de calcular
            insertar_bd: Si False, solo calcula sin insertar (útil para testing)

        Returns:
            Diccionario {estructura_id: [ids_con_conflicto]}
        """
        tiempo_inicio_total = timer()

        print("=" * 70)
        print(f"INICIANDO CÁLCULO DE CONFLICTOS CON {ENGINE}")
        print("=" * 70)
        print()

        # 1. CARGAR DATOS DE LA BD
        print("1. Cargando datos de la base de datos...")
        t0 = timer()
        query = EstructuraHorario.objects.order_by('id').values_list('id', 'bitset_comprimido')
        query_list = list(query)  # Forzar evaluación del queryset
        self.stats['tiempo_carga'] = timer() - t0
        print(f"   ✓ Tiempo de carga: {timedelta(seconds=self.stats['tiempo_carga'])}")
        print()

        # 2. PREPARAR DATOS (Conversión a numpy)
        print("2. Preparando datos (conversión a numpy arrays)...")
        t0 = timer()
        ids_list, numpy_arrays = self._preparar_datos(query_list)
        self.stats['tiempo_preparacion'] = timer() - t0

        self.stats['estructuras'] = len(ids_list)
        self.stats['comparaciones'] = len(ids_list) * (len(ids_list) - 1) // 2

        print(f"   ✓ Estructuras preparadas: {self.stats['estructuras']:,}")
        print(f"   ✓ Comparaciones a realizar: {self.stats['comparaciones']:,}")
        print(f"   ✓ Tiempo de preparación: {timedelta(seconds=self.stats['tiempo_preparacion'])}")
        print()

        # 3. CALCULAR CONFLICTOS (Core algorithm)
        print(f"3. Calculando conflictos (motor: {ENGINE})...")
        t0 = timer()
        pairs_idx = all_pairs_overlap_any(numpy_arrays)
        self.stats['tiempo_calculo'] = timer() - t0
        self.stats['conflictos_detectados'] = len(pairs_idx)

        print(f"   ✓ Conflictos detectados: {self.stats['conflictos_detectados']:,}")
        print(f"   ✓ Tiempo de cálculo: {timedelta(seconds=self.stats['tiempo_calculo'])}")
        if self.stats['tiempo_calculo'] > 0:
            velocidad = self.stats['comparaciones'] / self.stats['tiempo_calculo']
            print(f"   ✓ Velocidad: {velocidad:,.0f} comparaciones/segundo")
        print()

        # 4. CONSTRUIR DICCIONARIO
        print("4. Construyendo diccionario de conflictos...")
        t0 = timer()
        dict_conflictos = self._construir_diccionario(ids_list, pairs_idx)
        self.stats['tiempo_construccion_dict'] = timer() - t0
        print(f"   ✓ Tiempo de construcción: {timedelta(seconds=self.stats['tiempo_construccion_dict'])}")
        print()

        # 5. GUARDAR EN BD (opcional)
        if insertar_bd:
            print("5. Insertando conflictos en base de datos...")
            t0 = timer()
            self._guardar_conflictos_directo(ids_list, pairs_idx, limpiar_existentes)
            self.stats['tiempo_insercion'] = timer() - t0
            print(f"   ✓ Tiempo de inserción: {timedelta(seconds=self.stats['tiempo_insercion'])}")
            print()
        else:
            print("5. Inserción en BD omitida (modo testing)")
            self.stats['tiempo_insercion'] = 0
            self.stats['conflictos_insertados'] = 0
            print()

        # TIEMPO TOTAL
        self.stats['tiempo_total'] = timer() - tiempo_inicio_total

        self._log_estadisticas_finales()

        return dict_conflictos

    def _preparar_datos(self, query) -> Tuple[List[int], List[np.ndarray]]:
        """Convierte bitsets de BD a numpy arrays."""
        ids_list = []
        numpy_arrays = []

        for id_i, blob in query:
            # Padding para tamaño consistente
            if len(blob) < self.BYTES_PADDED:
                blob = blob + b'\x00' * (self.BYTES_PADDED - len(blob))

            numpy_arrays.append(np.frombuffer(blob, dtype=np.uint64))
            ids_list.append(id_i)

        return ids_list, numpy_arrays

    @transaction.atomic
    def _guardar_conflictos_directo(self, ids_list: List[int],
                                    pairs_idx: List[Tuple[int, int]],
                                    limpiar: bool):
        """
        Inserta conflictos directamente desde los pares de índices calculados.
        Esto es más simple y evita el paso intermedio del diccionario.
        """

        if limpiar:
            count_eliminados = ConflictoEstructura.objects.all().delete()[0]
            print(f"   → Conflictos eliminados: {count_eliminados:,}")

        conflictos_a_insertar = []
        count_total = 0

        # --- 1. Insertar los pares de conflictos (A vs B) ---
        print("   → Preparando pares (A vs B)...")
        for i, j in pairs_idx:
            id_a = ids_list[i]
            id_b = ids_list[j]

            # Creamos AMBAS direcciones para tu lógica de tabla
            conflictos_a_insertar.append(
                ConflictoEstructura(
                    estructura_a_id=id_a,
                    estructura_b_id=id_b,
                    minutos_conflicto=1  # ¡Valor de relleno!
                )
            )
            conflictos_a_insertar.append(
                ConflictoEstructura(
                    estructura_a_id=id_b,
                    estructura_b_id=id_a,
                    minutos_conflicto=1  # ¡Valor de relleno!
                )
            )
            count_total += 2

            if len(conflictos_a_insertar) >= self.BATCH_SIZE:
                ConflictoEstructura.objects.bulk_create(conflictos_a_insertar)
                print(f"   → Insertados: {count_total:,} conflictos...")
                conflictos_a_insertar = []

        # --- 2. Insertar los auto-conflictos (A vs A) ---
        print("   → Preparando auto-conflictos (A vs A)...")
        for id_a in ids_list:
            conflictos_a_insertar.append(
                ConflictoEstructura(
                    estructura_a_id=id_a,
                    estructura_b_id=id_a,
                    minutos_conflicto=1  # ¡Valor de relleno!
                )
            )
            count_total += 1

            if len(conflictos_a_insertar) >= self.BATCH_SIZE:
                ConflictoEstructura.objects.bulk_create(conflictos_a_insertar)
                print(f"   → Insertados: {count_total:,} conflictos...")
                conflictos_a_insertar = []

        # --- Lote final ---
        if conflictos_a_insertar:
            ConflictoEstructura.objects.bulk_create(conflictos_a_insertar)

        self.stats['conflictos_insertados'] = count_total
        print(f"   → Total insertado: {count_total:,} conflictos")

    def _construir_diccionario(self, ids_list: List[int], pairs_idx: List[Tuple[int, int]]) -> Dict[int, List[int]]:
        """Construye diccionario bidireccional de conflictos."""
        # Inicializar con self-reference (útil para algunas queries)
        dict_conflictos = {id_i: [id_i] for id_i in ids_list}

        for i, j in pairs_idx:
            id_1, id_2 = ids_list[i], ids_list[j]
            dict_conflictos[id_1].append(id_2)
            dict_conflictos[id_2].append(id_1)

        return dict_conflictos

    @transaction.atomic
    def _guardar_conflictos(self, dict_conflictos: Dict[int, List[int]], limpiar: bool):
        """Inserta conflictos en BD usando bulk_create."""

        if limpiar:
            count_eliminados = ConflictoEstructura.objects.all().delete()[0]
            print(f"   → Conflictos eliminados: {count_eliminados:,}")

        conflictos_a_insertar = []
        count = 0

        for id_a, ids_vecinos in dict_conflictos.items():
            for id_b in ids_vecinos:
                #if id_b == id_a:  # Skip self-reference
                    #continue

                conflictos_a_insertar.append(
                    ConflictoEstructura(
                        estructura_a_id=id_a,
                        estructura_b_id=id_b
                    )
                )
                count += 1

                # Insertar en lotes
                if len(conflictos_a_insertar) >= self.BATCH_SIZE:
                    ConflictoEstructura.objects.bulk_create(
                        conflictos_a_insertar,
                        ignore_conflicts=True
                    )
                    print(f"   → Insertados: {count:,} conflictos...")
                    conflictos_a_insertar = []

        # Lote final
        if conflictos_a_insertar:
            ConflictoEstructura.objects.bulk_create(
                conflictos_a_insertar,
                ignore_conflicts=True
            )

        self.stats['conflictos_insertados'] = count
        print(f"   → Total insertado: {count:,} conflictos")

    def _log_estadisticas_finales(self):
        """Muestra resumen final."""
        print()
        print("=" * 70)
        print("RESUMEN DE CÁLCULO DE CONFLICTOS")
        print("=" * 70)
        print(f"Motor utilizado:          {self.stats['engine']}")
        print(f"Estructuras procesadas:   {self.stats['estructuras']:,}")
        print(f"Comparaciones realizadas: {self.stats['comparaciones']:,}")
        print(f"Conflictos detectados:    {self.stats['conflictos_detectados']:,}")
        print(f"Conflictos insertados:    {self.stats['conflictos_insertados']:,}")
        print("-" * 70)
        print(f"Tiempo carga BD:          {timedelta(seconds=self.stats['tiempo_carga'])}")
        print(f"Tiempo preparación:       {timedelta(seconds=self.stats['tiempo_preparacion'])}")
        print(f"Tiempo cálculo:           {timedelta(seconds=self.stats['tiempo_calculo'])}")
        print(f"Tiempo construcción dict: {timedelta(seconds=self.stats['tiempo_construccion_dict'])}")
        print(f"Tiempo inserción BD:      {timedelta(seconds=self.stats['tiempo_insercion'])}")
        print("-" * 70)
        print(f"TIEMPO TOTAL:             {timedelta(seconds=self.stats['tiempo_total'])}")
        print("-" * 70)
        if self.stats['tiempo_calculo'] > 0:
            velocidad = self.stats['comparaciones'] / self.stats['tiempo_calculo']
            print(f"Velocidad:                {velocidad:,.0f} comparaciones/segundo")
        print("=" * 70)

    def obtener_estadisticas(self) -> Dict:
        """Retorna estadísticas del último cálculo."""
        return self.stats.copy()