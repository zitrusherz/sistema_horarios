# apps/data/etl/data_transformer.py
from datetime import datetime
import os
import sys
import re
from bitarray import bitarray as bt
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sistema_horarios.settings")
import django
django.setup()

from django.conf import settings



# DESPUÉS del setup, importar todo lo de Django
from data.models import (
    HorarioSeccion,
    Seccion,
    StgOferta
)

def tiempo_a_minutos_semanales(dia, tiempo_str):
    """
    Convierte día + tiempo a minutos absolutos desde lunes 00:00
    :param dia: string con el día de la semana (case-insensitive)
    :param tiempo_str: string en formato HH:MM:SS
    :return: minutos desde el lunes 00:00
    """
    if tiempo_str == "0:00:00":
        return 0

    try:
        # Minutos desde medianoche del día
        h, m, s = tiempo_str.split(':')
        minutos_dia = int(h) * 60 + int(m)

        # Offset del día en la semana
        offset_dias = {
            'lunes': 0, 'martes': 1440, 'miércoles': 2880,
            'jueves': 4320, 'viernes': 5760, 'sábado': 7200, 'domingo': 8640
        }

        # Normalizar el día a minúsculas y manejar acentos
        dia_normalizado = dia.lower().strip()
        dia_normalizado = dia_normalizado.replace('é', 'e')  # miércoles -> miercoles

        # Mapear variaciones comunes
        variaciones_dias = {
            'lu': 'lunes', 'ma': 'martes', 'mi': 'miércoles', 'miercoles': 'miércoles',
            'ju': 'jueves', 'vi': 'viernes', 'sa': 'sábado', 'sabado': 'sábado',
            'do': 'domingo'
        }

        if dia_normalizado in variaciones_dias:
            dia_normalizado = variaciones_dias[dia_normalizado]

        if dia_normalizado in offset_dias:
            return offset_dias[dia_normalizado] + minutos_dia
        else:
            print(f"Advertencia: Día no reconocido '{dia}'. Usando lunes como default.")
            return minutos_dia  # Default a lunes

    except Exception as e:
        print(f"Error procesando tiempo '{tiempo_str}' para día '{dia}': {e}")
        return 0

def minutos_a_tiempo(minutos_semanales):
    """
    Convierte minutos absolutos de la semana a formato HH:MM:00
    :param minutos_semanales: minutos desde el lunes 00:00
    :return: string en formato HH:MM:00
    """
    if minutos_semanales == 0:
        return "0:00:00"

    # Encontrar el día y convertir a minutos del día
    if minutos_semanales >= 7200:  # Sábado
        minutos_dia = minutos_semanales - 7200
    elif minutos_semanales >= 5760:  # Viernes
        minutos_dia = minutos_semanales - 5760
    elif minutos_semanales >= 4320:  # Jueves
        minutos_dia = minutos_semanales - 4320
    elif minutos_semanales >= 2880:  # Miércoles
        minutos_dia = minutos_semanales - 2880
    elif minutos_semanales >= 1440:  # Martes
        minutos_dia = minutos_semanales - 1440
    else:  # Lunes
        minutos_dia = minutos_semanales

    h = minutos_dia // 60
    m = minutos_dia % 60
    return f"{h:02d}:{m:02d}:00"

def parse_id_unico(id_unico: str):

    rangos = id_unico.split('|')
    periodos = []

    for rango in rangos:
        inicio_str, fin_str = map(int ,rango.split('-'))
        periodos.append({'inicio':inicio_str, 'fin':fin_str})

    return periodos

def extraer_horario_info(horario_str: str) -> list:
    """
    Extrae información detallada de horarios de una cadena de texto.

    Args:
        horario_str: String con formato "Día HH:MM:SS-HH:MM:SS; ..."

    Returns:
        Lista de diccionarios con información detallada de cada horario
    """
    horarios = [h.strip() for h in horario_str.split(';')]
    print(horarios)
    horarios_info = []

    dias_map = {
        'Lunes': 1, 'Martes': 2, 'Miércoles': 3, 'Jueves': 4,
        'Viernes': 5, 'Sábado': 6, 'Domingo': 7
    }

    for horario in horarios:
        # Formato: "Miércoles 08:31:00-12:10:00"
        match = re.match(r'(\w+)\s+(\d{2}:\d{2}:\d{2})-(\d{2}:\d{2}:\d{2})', horario)
        if match:
            dia, inicio_str, fin_str = match.groups()

            # Convertir strings de tiempo a objetos time
            inicio_time = datetime.strptime(inicio_str, '%H:%M:%S').time()
            fin_time = datetime.strptime(fin_str, '%H:%M:%S').time()

            # Calcular minutos semanales
            inicio_minutos_semanales = tiempo_a_minutos_semanales(dia.lower(), inicio_str)
            fin_minutos_semanales = tiempo_a_minutos_semanales(dia.lower(), fin_str)

            # Calcular duración en minutos
            duracion_minutos = fin_minutos_semanales - inicio_minutos_semanales

            horarios_info.append({
                'dia': dia,
                'dia_id': dias_map.get(dia, 0),  # Cambiar 'dia_num' por 'dia_id'
                'hora_inicio': inicio_time,
                'hora_fin': fin_time,
                'inicio_minutos_semanales': inicio_minutos_semanales,
                'fin_minutos_semanales': fin_minutos_semanales,
                'duracion_minutos': duracion_minutos
            })

    return horarios_info

def combinar_intervalos(intervalos) -> list:
    """
    Combina una lista de intervalos (inicio, fin) en minutos si están separados por <=11 minutos.
    """
    if not intervalos:
        return []

    #Ordena los intervalos por su hora de inicio (primer elemento de cada tupla)
    intervalos_ordenados = sorted(intervalos, key=lambda x: x[0])

    combinados = []

    #Toma el primer intervalo como punto de partida
    actual_inicio, actual_fin = intervalos_ordenados[0]

    #Itera sobre los intervalos restantes (empezando desde el segundo)
    for inicio, fin in intervalos_ordenados[1:]:

        #Verifica si el intervalo actual se solapa o está cerca (<=11 min) del siguiente
        if inicio <= actual_fin + 11:
            #Si hay solapamiento o proximidad, extiende el intervalo actual
            actual_fin = max(actual_fin, fin)
        else:
            #Si no hay solapamiento, guarda el intervalo actual y comienza uno nuevo
            combinados.append((actual_inicio, actual_fin))
            actual_inicio, actual_fin = inicio, fin
    #Después del bucle, añade el último intervalo procesado
    combinados.append((actual_inicio, actual_fin))

    #Retorna la lista de intervalos combinados
    return combinados

def crear_bitset_semanal(inicio_min_semanal, fin_min_semanal):
    """
    Crea un bitset para los dias del lunes al sabado (8640 minutos) marcando
    el horario de una clase específica.

    :param inicio_min_semanal: minutos desde medianoche del inicio de la clase
    :param fin_min_semanal: minutos desde medianoche del fin de la clase
    :return: bitarray representando la semana con 1s en el horario de la clase
    """
    bitset = bt(8640)
    if fin_min_semanal <= 8640:
        bitset[inicio_min_semanal:fin_min_semanal] = bt('1') * (fin_min_semanal - inicio_min_semanal)
    return bitset

def detectar_conflictos(bitset1, bitset2):
    """
    Detecta si dos bitsets tienen conflictos de horario.

    :param bitset1: primer bitset
    :param bitset2: segundo bitset
    :return: True si hay conflicto, False si no
    """
    conflicto = bitset1 & bitset2  # AND bit a bit
    return conflicto.any()  # True si hay al menos un bit en 1


filas_stg = StgOferta.objects.only("id","periodo_codigo", "sede", "carrera", "plan", "jornada","nivel" , "sigla",
                                   "asignatura" , "seccion", "horario_raw", "docente_raw", "virtual_sincronica")

lista_dicc_id_horario = []
count = 0
for fila in filas_stg:

    horarios_info = extraer_horario_info(fila.horario_raw)
    print(horarios_info)
    count += 1
    if count == 10:
        break
    intervalos = []
"""    for horario in horarios_info:
        intervalos.append((horario['inicio_minutos_semanales'], horario['fin_minutos_semanales']))

    intervalos_combinados = combinar_intervalos(intervalos)

    bitset_clase = bt(8640)
    for inicio, fin in intervalos_combinados:
        bitset_clase[inicio:fin] = bt('1') * (fin - inicio)

    lista_dicc_id_horario.append({
        'stg_oferta_id': fila.id,
        'horarios_info': horarios_info,
        'bitset_horario': bitset_clase
    })"""
"""
for i in range(10):

    print(lista_dicc_id_horario[i])"""