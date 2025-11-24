import re
from datetime import datetime
from functools import lru_cache
from itertools import groupby
from operator import itemgetter
from data.models import StgOferta

# ============================================================================
# CONSTANTES
# ============================================================================

DIAS_MAP = {
    'lunes': 1, 'martes': 2, 'miercoles': 3, 'jueves': 4,
    'viernes': 5, 'sabado': 6, 'domingo': 7
}

DIAS_OFFSET = {
    'lunes': 0, 'martes': 1440, 'miercoles': 2880,
    'jueves': 4320, 'viernes': 5760, 'sabado': 7200, 'domingo': 8640
}

DIAS_ABREV = {
    'lu': 'lunes', 'ma': 'martes', 'mi': 'miercoles',
    'ju': 'jueves', 'vi': 'viernes', 'sa': 'sabado', 'do': 'domingo'
}

#MINUTOS_SEMANA = 8640  # Lunes 00:00 a Sábado 23:59
"""

"""

GAP_COMBINAR = 11  # Minutos máximos de gap para combinar intervalos


# ============================================================================
# UTILIDADES DE TIEMPO
# ============================================================================

def tiempo_a_minutos_semanales(dia: str, tiempo_str: str) -> int:
    """
    Convierte día + tiempo a minutos absolutos desde lunes 00:00.

    Args:
        dia: Día de la semana (case-insensitive)
        tiempo_str: Tiempo en formato HH:MM:SS

    Returns:
        Minutos desde el lunes 00:00
    """
    if tiempo_str == "0:00:00":
        return 0

    try:
        h, m, _ = tiempo_str.split(':')
        minutos_dia = int(h) * 60 + int(m)

        # Normalizar día
        dia_norm = dia.lower().strip().replace('é', 'e')
        dia_norm = DIAS_ABREV.get(dia_norm, dia_norm)

        if dia_norm not in DIAS_OFFSET:
            print(f"Advertencia: Día no reconocido '{dia}'. Usando lunes como default.")
            return minutos_dia

        return DIAS_OFFSET[dia_norm] + minutos_dia

    except Exception as e:
        print(f"Error procesando tiempo '{tiempo_str}' para día '{dia}': {e}")
        return 0


def minutos_a_tiempo(minutos_semanales: int) -> str:
    """
    Convierte minutos absolutos de la semana a formato HH:MM:00.

    Args:
        minutos_semanales: Minutos desde el lunes 00:00

    Returns:
        String en formato HH:MM:00
    """
    if minutos_semanales == 0:
        return "0:00:00"

    # Calcular minutos del día
    if minutos_semanales >= 7200:
        minutos_dia = minutos_semanales - 7200
    elif minutos_semanales >= 5760:
        minutos_dia = minutos_semanales - 5760
    elif minutos_semanales >= 4320:
        minutos_dia = minutos_semanales - 4320
    elif minutos_semanales >= 2880:
        minutos_dia = minutos_semanales - 2880
    elif minutos_semanales >= 1440:
        minutos_dia = minutos_semanales - 1440
    else:
        minutos_dia = minutos_semanales

    h = minutos_dia // 60
    m = minutos_dia % 60
    return f"{h:02d}:{m:02d}:00"


# ============================================================================
# PARSEO DE HORARIOS
# ============================================================================

def reemplazar_abrev_dia(horario_str: str) -> str:
    """Reemplaza abreviaciones de días usando regex."""
    horario_str = horario_str.lower()

    if re.match(r'^\s*0+:0+:0+\s*-\s*0+:0+:0+\s*$', horario_str):
        return horario_str

    patron = re.compile(r'\b(' + '|'.join(DIAS_ABREV.keys()) + r')\b', flags=re.IGNORECASE)
    return patron.sub(lambda m: DIAS_ABREV[m.group(1)], horario_str)


def extraer_horario_info(horario_str: str) -> dict:
    """
    Extrae información detallada de horarios de una cadena.

    Args:
        horario_str: String con formato "Día HH:MM:SS-HH:MM:SS; ..."

    Returns:
        Dict con información del horario (solo un horario, no lista)
    """
    if not horario_str or not horario_str.strip():
        return {}

    # Caso especial: horario vacío
    if re.match(r'^\s*0+:0+:0+\s*-\s*0+:0+:0+\s*$', horario_str):
        return {
            'dia': 'sin dia',
            'dia_id': 10,
            'hora_inicio': datetime.strptime('00:00:00', '%H:%M:%S').time(),
            'hora_fin': datetime.strptime('00:00:00', '%H:%M:%S').time(),
            'inicio_minutos_semanales': 0,
            'fin_minutos_semanales': 0,
            'duracion_minutos': 0
        }

    horario_str = reemplazar_abrev_dia(horario_str)
    horarios = [h.strip() for h in horario_str.split(';') if h.strip()]
    horarios_info = {}

    for horario in horarios:
        if re.match(r'^\s*0+:0+:0+\s*-\s*0+:0+:0+\s*$', horario):
            horarios_info = {
                'dia': 'sin dia',
                'dia_id': 10,
                'hora_inicio': datetime.strptime('00:00:00', '%H:%M:%S').time(),
                'hora_fin': datetime.strptime('00:00:00', '%H:%M:%S').time(),
                'inicio_minutos_semanales': 0,
                'fin_minutos_semanales': 0,
                'duracion_minutos': 0
            }
            continue

        match = re.match(r'(\w+)\s+(\d{1,2}:\d{2}:\d{2})\s*-\s*(\d{1,2}:\d{2}:\d{2})', horario)
        if match:
            dia, inicio_str, fin_str = match.groups()
            dia = dia.lower()

            inicio_time = datetime.strptime(inicio_str, '%H:%M:%S').time()
            fin_time = datetime.strptime(fin_str, '%H:%M:%S').time()

            inicio_min = tiempo_a_minutos_semanales(dia, inicio_str)
            fin_min = tiempo_a_minutos_semanales(dia, fin_str)

            horarios_info = {
                'dia': dia,
                'dia_id': DIAS_MAP.get(dia, 0),
                'hora_inicio': inicio_time,
                'hora_fin': fin_time,
                'inicio_minutos_semanales': inicio_min,
                'fin_minutos_semanales': fin_min,
                'duracion_minutos': fin_min - inicio_min
            }

    return horarios_info


@lru_cache(maxsize=200_000)
def _parse_cached(horario_raw: str):
    """Cache para parseo de horarios."""
    return extraer_horario_info(horario_raw)


# ============================================================================
# COMBINACIÓN DE INTERVALOS
# ============================================================================

def combinar_intervalos_pre_ordenado(intervalos_ordenados: list) -> list:
    """
    Combina intervalos ordenados que están separados por <=11 minutos.
    Complejidad: O(N).

    Args:
        intervalos_ordenados: Lista de tuplas (inicio, fin) ya ordenadas por inicio

    Returns:
        Lista de tuplas combinadas
    """
    if not intervalos_ordenados:
        return []

    combinados = []
    actual_inicio, actual_fin = intervalos_ordenados[0]

    for inicio, fin in intervalos_ordenados[1:]:
        if inicio <= actual_fin + GAP_COMBINAR:
            actual_fin = max(actual_fin, fin)
        else:
            combinados.append((actual_inicio, actual_fin))
            actual_inicio, actual_fin = inicio, fin

    combinados.append((actual_inicio, actual_fin))
    return combinados




# ============================================================================
# PROCESAMIENTO PRINCIPAL
# ============================================================================

def procesar_horarios_staging():
    """
    Procesa horarios desde staging, agrupa y combina intervalos.
    """
    campos_clave = [
        "sede", "carrera", "plan", "sigla", "jornada", "nivel",
        "seccion", "docente_raw", "virtual_sincronica", "periodo_codigo"
    ]
    campo_a_procesar = "horario_raw"

    # FASE 1: Agrupar horarios
    _start = perf_counter()
    horarios_agrupados = defaultdict(list)

    qs = (
        StgOferta.objects
        .values_list(*campos_clave, campo_a_procesar)
        .order_by(*campos_clave)
        .iterator(chunk_size=5000)
    )

    get_key = itemgetter(*range(len(campos_clave)))
    get_horario = itemgetter(len(campos_clave))

    for clave, grupo in groupby(qs, key=get_key):
        append = horarios_agrupados[clave].append
        for fila_tupla in grupo:
            horario_raw = get_horario(fila_tupla)
            if not horario_raw:
                continue
            info = _parse_cached(horario_raw)
            if info:
                append(info)

    _elapsed = perf_counter() - _start
    print(f"Agrupación: {_elapsed:.4f}s - {len(horarios_agrupados)} grupos")

    # FASE 2: Combinar intervalos
    _start = perf_counter()
    horarios_combinados = {}

    for clave, lista_horarios in horarios_agrupados.items():
        # Separar casos especiales
        casos_especiales = [h for h in lista_horarios if h.get('dia') == 'sin dia']
        horarios_regulares = [h for h in lista_horarios if h.get('dia') != 'sin dia']

        # Ordenar y agrupar por día
        horarios_regulares.sort(key=lambda h: h['inicio_minutos_semanales'])

        horarios_por_dia = defaultdict(list)
        for horario in horarios_regulares:
            horarios_por_dia[horario['dia']].append(
                (horario['inicio_minutos_semanales'], horario['fin_minutos_semanales'])
            )

        # Combinar intervalos por día
        horarios_combinados_lista = []
        for dia, intervalos in horarios_por_dia.items():
            intervalos_combinados = combinar_intervalos_pre_ordenado(intervalos)

            for inicio_min, fin_min in intervalos_combinados:
                horarios_combinados_lista.append({
                    'dia': dia,
                    'dia_id': DIAS_MAP.get(dia, 0),
                    'hora_inicio': datetime.strptime(minutos_a_tiempo(inicio_min), '%H:%M:%S').time(),
                    'hora_fin': datetime.strptime(minutos_a_tiempo(fin_min), '%H:%M:%S').time(),
                    'inicio_minutos_semanales': inicio_min,
                    'fin_minutos_semanales': fin_min,
                    'duracion_minutos': fin_min - inicio_min
                })

        # Re-unir casos especiales
        horarios_combinados_lista.extend(casos_especiales)
        horarios_combinados[clave] = horarios_combinados_lista

    _elapsed = perf_counter() - _start
    print(f"Combinación: {_elapsed:.4f}s")

    return horarios_combinados



from time import perf_counter
from collections import defaultdict




