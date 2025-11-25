from bitarray import bitarray as bt
from bitarray import frozenbitarray
from data.models import EstructuraHorario
from ordered_set import OrderedSet
import hashlib


# Constantes
MINUTOS_POR_HORA = 60
HORAS_DIA_COMPLETO = 24
MINUTOS_DIA_COMPLETO = HORAS_DIA_COMPLETO * MINUTOS_POR_HORA  # 1440

# Rango de horario válido
HORA_INICIO = 8  # 08:00
HORA_FIN = 23  # 23:00
HORAS_DIA_BITSET = HORA_FIN - HORA_INICIO  # 15 horas
MINUTOS_DIA_BITSET = HORAS_DIA_BITSET * MINUTOS_POR_HORA  # 900 minutos

DIAS_SEMANA = 6  # Lunes a sábado
MINUTOS_SEMANAL_BITSET = DIAS_SEMANA * MINUTOS_DIA_BITSET  # 5400 minutos

OFFSET_INICIO_DIA = HORA_INICIO * MINUTOS_POR_HORA  # 480 minutos


def calcular_hash(frozen_bitset: frozenbitarray) -> str:
    """
    Calcula hash SHA256 determinístico del bitset.

    Garantiza:
    - Mismo bitset → Mismo hash (siempre)
    - Diferentes máquinas → Mismo hash
    - Diferentes momentos → Mismo hash
    - Funciona incluso con reinserción años después

    Returns:
        String hexadecimal de 64 caracteres
    """
    bitset_bytes = frozen_bitset.tobytes()
    hash_obj = hashlib.sha256(bitset_bytes)
    return hash_obj.hexdigest()

def validar_hora_en_rango(minutos_en_dia: int) -> None:
    """
    Valida que los minutos del día estén en el rango válido.

    Raises:
        ValueError: Si está fuera del rango 08:00-23:00
    """
    hora = minutos_en_dia // MINUTOS_POR_HORA
    minuto = minutos_en_dia % MINUTOS_POR_HORA

    if hora < HORA_INICIO or hora >= HORA_FIN:
        raise ValueError(
            f"Hora fuera del rango válido ({HORA_INICIO:02d}:00-{HORA_FIN:02d}:00). "
            f"Hora recibida: {hora:02d}:{minuto:02d}"
        )


def minutos_semanales_a_posicion(minutos_semanales: int) -> int:
    """
    Convierte minutos semanales (desde lunes 00:00) a posición en bitset.

    Args:
        minutos_semanales: Minutos desde lunes 00:00

    Returns:
        Posición en bitset [0, 5400)

    Raises:
        ValueError: Si la hora está fuera del rango válido
    """
    # Descomponer
    dia = minutos_semanales // MINUTOS_DIA_COMPLETO
    minutos_en_dia = minutos_semanales % MINUTOS_DIA_COMPLETO

    # Validar
    validar_hora_en_rango(minutos_en_dia)

    # Mapear a bitset
    minutos_desde_inicio = minutos_en_dia - OFFSET_INICIO_DIA
    posicion = dia * MINUTOS_DIA_BITSET + minutos_desde_inicio

    return posicion


def crear_bitset_semanal(inicio_min_semanal: int, fin_min_semanal: int) -> bt:
    """
    Crea un bitset para la semana con rango horario 08:00-23:00.

    Args:
        inicio_min_semanal: Minutos desde lunes 00:00
        fin_min_semanal: Minutos desde lunes 00:00

    Returns:
        bitarray de 5400 bits con 1s en el rango especificado

    Raises:
        ValueError: Si las horas están fuera del rango válido
    """
    if inicio_min_semanal >= fin_min_semanal:
        # Rango vacío
        return bt(MINUTOS_SEMANAL_BITSET)

    # Convertir a posiciones en bitset
    try:
        inicio_pos = minutos_semanales_a_posicion(inicio_min_semanal)
        fin_pos = minutos_semanales_a_posicion(fin_min_semanal)
    except ValueError as e:
        # Log del error con contexto
        print(f"Error al crear bitset: {e}")
        print(f"  inicio_min_semanal: {inicio_min_semanal}")
        print(f"  fin_min_semanal: {fin_min_semanal}")
        raise

    # Crear bitset
    bitset = bt(MINUTOS_SEMANAL_BITSET)

    # Verificar que posiciones sean válidas
    if fin_pos > MINUTOS_SEMANAL_BITSET:
        raise ValueError(
            f"Posición final excede tamaño del bitset: {fin_pos} > {MINUTOS_SEMANAL_BITSET}"
        )

    # Setear bits en el rango
    if fin_pos <= MINUTOS_SEMANAL_BITSET:
        bitset[inicio_pos:fin_pos] = True

    return bitset


def test_con_tus_datos():
    """Test con tus 2,612 estructuras."""
    from ordered_set import OrderedSet

    bitsets_unicos = OrderedSet()
    hashes_vistos = set()

    # Simular carga de 2,612 estructuras
    for i in range(2612):
        # Crear bitset único (simulado)
        ba = bt(5400)
        ba[i:i + 100] = True  # Patrón único
        frozen = frozenbitarray(ba)

        # Calcular hash
        hash_val = calcular_hash(frozen)

        # Verificar que no hay colisiones
        assert hash_val not in hashes_vistos, f"¡Colisión en estructura {i}!"

        hashes_vistos.add(hash_val)
        bitsets_unicos.add(frozen)

    print(f"✓ {len(hashes_vistos)} hashes únicos generados")
    print(f"✓ 0 colisiones detectadas")

    # Re-calcular hashes para verificar determinismo
    for frozen in bitsets_unicos:
        hash1 = calcular_hash(frozen)
        hash2 = calcular_hash(frozen)
        assert hash1 == hash2, "Hash no determinístico!"

    print("✓ Determinismo verificado en todas las estructuras")


def obtener_o_crear_estructura(frozen_bitset):
    """
    Obtiene estructura existente por hash, o crea nueva con id auto.
    """
    hash_val = calcular_hash(frozen_bitset)

    # Buscar por hash
    estructura = EstructuraHorario.objects.filter(id_unico=hash_val).first()

    if estructura:
        return estructura, False

    # Crear nueva (id se genera automáticamente)
    estructura = EstructuraHorario(id_unico=hash_val)
    estructura.set_bitset(frozen_bitset)
    estructura.save()  # Django asigna id automáticamente

    return estructura, True

def crear_dict_bitset(frozen_bitset: frozenbitarray) -> dict:
    """
    Crea dict con bitset, hash y conflictos iniciales.
    """
    hash_val = calcular_hash(frozen_bitset)
    dict_bitset = {
        "bitset": frozen_bitset,
        "hash": hash_val,
        "conflictos": set()
    }
    return dict_bitset




def existe_conflictos(bitset1: frozenbitarray, bitset2: frozenbitarray) -> bool:
    """
    Obtiene número de minutos en conflicto entre dos bitsets.
    """
    conflicto = bitset1 & bitset2

    if conflicto.any():
        return True
    return False

def procesar_dict_bitset(dict_bitset1: dict, dict_bitset2: dict) -> list:
    """
    Procesa dos dicts de bitsets y verifica conflictos.
    """
    conflictos1 = set()
    conflictos2 = set()

    if existe_conflictos(dict_bitset1["bitset"], dict_bitset2["bitset"]):
        conflictos1.add(dict_bitset2["hash"])
        conflictos2.add(dict_bitset1["hash"])

    dict_bitset1["conflictos"] |= conflictos1
    dict_bitset2["conflictos"] |= conflictos2

    return [dict_bitset1, dict_bitset2]

def procesar_lista_dict_bitsets(lista_dict_bitsets: list) -> list:
    """
    Procesa lista de dicts de bitsets y verifica conflictos.
    """
    n = len(lista_dict_bitsets)

    for i in range(n):
        for j in range(i + 1, n):
            dict_bitset1 = lista_dict_bitsets[i]
            dict_bitset2 = lista_dict_bitsets[j]
            lista_resultado = procesar_dict_bitset(dict_bitset1, dict_bitset2)
            lista_dict_bitsets[i] = lista_resultado[0]
            lista_dict_bitsets[j] = lista_resultado[1]

    return lista_dict_bitsets



def procesar_orderedset_bitsets(orderedset_bitsets: OrderedSet) -> list:
    """
    Procesa OrderedSet de bitsets y verifica conflictos.
    """
    lista_dict_bitsets = []

    # Crear lista de dicts
    for frozen_bitset in orderedset_bitsets:
        dict_bitset = crear_dict_bitset(frozen_bitset)
        lista_dict_bitsets.append(dict_bitset)

    # Verificar conflictos
    lista_resultado = procesar_lista_dict_bitsets(lista_dict_bitsets)

    return lista_resultado


