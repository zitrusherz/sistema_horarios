import os
import sys
import django
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from scipy.signal import convolve2d
from bitarray import bitarray, frozenbitarray

# ==========================================
# 0. CONFIGURACIÓN DEL ENTORNO
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

# Ajusta 'sistema_horarios.settings' al nombre real de tu proyecto si es diferente
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sistema_horarios.settings')

print("🔄 Cargando entorno de Django...")
django.setup()
print("✅ ¡Entorno cargado!")

# ==========================================
# IMPORTS DE MODELOS (POST-SETUP)
# ==========================================
# Importamos modelos despues de django.setup()
from django.db.models import Count, Q
# Asegúrate de que tu app se llame 'data'
from data.models import EstructuraHorario, Seccion


# ==========================================
# 1. UTILIDADES
# ==========================================

def gestionar_carpetas():
    """Crea las carpetas necesarias para salidas en el directorio actual."""
    carpetas = ['graficos_bitset', 'estadisticas_txt']
    rutas_creadas = []
    for c in carpetas:
        ruta = os.path.join(BASE_DIR, c)
        if not os.path.exists(ruta):
            os.makedirs(ruta)
            print(f"📁 Carpeta creada: {ruta}")
        rutas_creadas.append(ruta)
    return rutas_creadas[0], rutas_creadas[1]


def bitset_a_matriz_semanal(bitset):
    """
    Convierte bitset 5400 bits -> Matriz (900 min x 6 días).
    Retorna: np.array shape (900, 6)
    """
    # Asegurar compatibilidad si es frozenbitarray
    if hasattr(bitset, '__class__') and 'frozen' in bitset.__class__.__name__.lower():
        bitset = bitarray(bitset)

    if len(bitset) != 5400:
        return np.zeros((900, 6), dtype=int)

    try:
        # Convertir a lista de enteros (0/1) y luego a numpy array
        arr = np.array(bitset.tolist(), dtype=int)
        # Reshape: 6 días (filas) x 900 min (cols) -> Transponer a 900 min (filas) x 6 días (cols)
        matriz = arr.reshape(6, 900).T
        return matriz
    except Exception as e:
        print(f"Error procesando bitset: {e}")
        return np.zeros((900, 6), dtype=int)


# ==========================================
# 2. CÁLCULO DE DATOS MAESTROS
# ==========================================

def obtener_matriz_densidad_ponderada():
    """
    Obtiene la matriz de ocupación REAL.
    Pondera cada bitset por el número de secciones activas que lo usan.
    """
    print("📊 Consultando base de datos y calculando densidad...")

    # 1. Obtenemos el conteo de secciones por estructura DESDE el modelo Seccion.
    # Esto evita inyectar atributos 'mágicos' (num_secciones) en el modelo EstructuraHorario.
    # Retorna una lista de tuplas: [(estructura_id, total), ...]
    print("   Contando secciones activas por estructura...")
    conteos_db = Seccion.objects.filter(
        activa=True,
        estructura_horario__isnull=False
    ).values('estructura_horario').annotate(
        total=Count('id')
    ).values_list('estructura_horario', 'total')

    # Convertimos a diccionario para búsqueda rápida: {id_estructura: cantidad}
    mapa_conteos = dict(conteos_db)

    if not mapa_conteos:
        print("⚠️ No se encontraron secciones activas vinculadas a estructuras.")
        return None, 0

    # 2. Traemos solo las estructuras que tienen uso
    ids_en_uso = list(mapa_conteos.keys())
    estructuras = EstructuraHorario.objects.filter(
        id__in=ids_en_uso,
        bitset_comprimido__isnull=False
    )

    cantidad_estructuras = estructuras.count()
    print(f"   Procesando {cantidad_estructuras} estructuras únicas...")

    # Matriz acumuladora (900 minutos x 6 días)
    densidad_total = np.zeros((900, 6), dtype=np.int64)
    total_secciones = 0

    for est in estructuras:
        # Obtenemos el peso desde nuestro diccionario externo
        n = mapa_conteos.get(est.id, 0)

        if n > 0 and est.bitset_comprimido:
            # Descomprimir bytes a bitarray
            bt = bitarray()
            bt.frombytes(est.bitset_comprimido)

            # Convertir a matriz y sumar ponderado
            matriz = bitset_a_matriz_semanal(bt)
            densidad_total += (matriz * n)
            total_secciones += n

    print(f"📦 Total de secciones procesadas (volumen real): {total_secciones}")
    return densidad_total, total_secciones


# ==========================================
# 3. GENERACIÓN DE GRÁFICOS
# ==========================================

def graficar_densidad_y_marginales(densidad, total_secciones, carpeta_img):
    """
    Genera un panel compuesto: Mapa de calor + Perfil por Hora + Perfil por Día.
    """
    fig = plt.figure(figsize=(20, 12))
    gs = GridSpec(2, 2, width_ratios=[3, 1], height_ratios=[1, 4], wspace=0.1, hspace=0.1)

    dias_labels = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']

    # Ejes de hora (cada 60 mins)
    horas_indices = range(0, 900, 60)
    horas_texto = [f"{8 + h // 60}:00" for h in horas_indices]

    # --- 1. Perfil Diario (Arriba) ---
    ax_dia = fig.add_subplot(gs[0, 0])
    carga_diaria = densidad.sum(axis=0)  # Suma vertical
    ax_dia.bar(range(6), carga_diaria, color='#4A90E2', alpha=0.8)
    ax_dia.set_xticks([])
    ax_dia.set_title(f"Volumen de Clases por Día (Total Secciones: {total_secciones})",
                     fontsize=14, fontweight='bold')
    ax_dia.grid(axis='y', alpha=0.3)

    for i, v in enumerate(carga_diaria):
        ax_dia.text(i, v, str(v), ha='center', va='bottom', fontweight='bold', fontsize=9)

    # --- 2. Mapa de Calor (Centro) ---
    ax_map = fig.add_subplot(gs[1, 0])
    im = ax_map.imshow(densidad, cmap='inferno_r', aspect='auto', interpolation='nearest')

    ax_map.set_xticks(range(6))
    ax_map.set_xticklabels(dias_labels, fontsize=12, fontweight='bold')
    ax_map.set_yticks(horas_indices)
    ax_map.set_yticklabels(horas_texto)
    ax_map.set_ylabel("Hora del Día", fontsize=12)
    ax_map.grid(which='major', color='white', linestyle='-', linewidth=0.5, alpha=0.1)

    # --- 3. Perfil Horario (Derecha) ---
    ax_hora = fig.add_subplot(gs[1, 1])
    carga_horaria = densidad.sum(axis=1)  # Suma horizontal

    # Invertido para alinear con mapa (0 arriba)
    ax_hora.plot(carga_horaria, range(900), color='#D0021B', linewidth=2)
    ax_hora.fill_betweenx(range(900), 0, carga_horaria, color='#D0021B', alpha=0.2)
    ax_hora.set_ylim(900, 0)
    ax_hora.set_yticks([])
    ax_hora.set_xlabel("Secciones Simultáneas", fontweight='bold')
    ax_hora.grid(True, alpha=0.3)

    promedio = carga_horaria.mean()
    ax_hora.axvline(promedio, color='gray', linestyle='--', label='Promedio')
    ax_hora.legend()

    # Barra de color manual
    cbar_ax = fig.add_axes([0.92, 0.15, 0.02, 0.7])
    cbar = plt.colorbar(im, cax=cbar_ax)
    cbar.set_label('Cantidad de Secciones Activas', fontweight='bold')

    ruta = os.path.join(carpeta_img, '1_densidad_oferta_academica.png')
    plt.savefig(ruta, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Gráfico guardado: {ruta}")


def graficar_friccion_bloques(densidad, carpeta_img, bloque_min=40):
    """
    Calcula dónde es posible meter un bloque de X minutos usando convolución.
    """
    # Kernel vertical de 'bloque_min' minutos
    kernel = np.ones((bloque_min, 1))

    # Convolución 'valid' reduce el tamaño del output en (bloque_min - 1)
    mapa_costo = convolve2d(densidad, kernel, mode='valid')

    filas, cols = mapa_costo.shape

    fig, ax = plt.subplots(figsize=(12, 10))
    im = ax.imshow(mapa_costo, cmap='RdYlGn_r', aspect='auto')

    dias = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']
    ax.set_xticks(range(6))
    ax.set_xticklabels(dias, fontsize=12)

    horas_indices = range(0, filas, 60)
    horas_texto = [f"{8 + h // 60}:00" for h in horas_indices]
    ax.set_yticks(horas_indices)
    ax.set_yticklabels(horas_texto)

    ax.set_title(f"MAPA DE FRICCIÓN: Bloques de {bloque_min} minutos\n"
                 f"(Verde = Fácil insertar | Rojo = Difícil)", fontsize=14, fontweight='bold')

    cbar = plt.colorbar(im)
    cbar.set_label('Índice de Conflicto (Suma ocupación ventana)', fontweight='bold')

    ruta = os.path.join(carpeta_img, f'2_mapa_friccion_{bloque_min}min.png')
    plt.savefig(ruta, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✅ Gráfico guardado: {ruta}")
    return mapa_costo


def graficar_probabilidad_conflicto(densidad, carpeta_img):
    """
    Grafica la probabilidad combinatoria de conflicto: N * (N-1) / 2
    """
    # Asegurar no negativos
    densidad_safe = np.maximum(densidad, 0)
    # Cálculo combinatorio
    riesgo = (densidad_safe * (densidad_safe - 1)) / 2

    fig, ax = plt.subplots(figsize=(14, 8))
    im = ax.imshow(riesgo, cmap='magma', aspect='auto', interpolation='nearest')

    ax.set_title("RIESGO DE COLISIÓN (Teoría de Grafos)\nPares de secciones en riesgo de choque",
                 fontsize=14, fontweight='bold')

    dias = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']
    ax.set_xticks(range(6))
    ax.set_xticklabels(dias)

    horas_indices = range(0, 900, 60)
    horas_texto = [f"{8 + h // 60}:00" for h in horas_indices]
    ax.set_yticks(horas_indices)
    ax.set_yticklabels(horas_texto)

    plt.colorbar(im, label='Pares Potenciales de Conflicto')

    ruta = os.path.join(carpeta_img, '3_riesgo_colision.png')
    plt.savefig(ruta, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Gráfico guardado: {ruta}")


# ==========================================
# 4. REPORTE DE TEXTO (TXT)
# ==========================================

def guardar_estadisticas_txt(densidad, total_secciones, mapa_costo, carpeta_txt):
    """
    Genera un archivo .txt con métricas clave.
    """
    ruta = os.path.join(carpeta_txt, 'estadisticas_algoritmo.txt')

    # 1. Análisis Horario
    perfil_horario = densidad.sum(axis=1)

    if len(perfil_horario) == 0:
        print("⚠️ No hay datos para generar estadísticas.")
        return

    idx_pico = perfil_horario.argmax()

    # Convertir a float para poder usar np.inf
    perfil_float = perfil_horario.astype(float)
    perfil_sin_ceros = np.where(perfil_float == 0, np.inf, perfil_float)

    # Encontrar el mínimo que no sea cero
    if np.all(perfil_sin_ceros == np.inf):
        idx_valle = 0
        valle_valor = 0
    else:
        idx_valle = perfil_sin_ceros.argmin()
        valle_valor = perfil_horario[idx_valle]

    hora_pico_str = f"{8 + idx_pico // 60}:{idx_pico % 60:02d}"
    hora_valle_str = f"{8 + idx_valle // 60}:{idx_valle % 60:02d}"

    # 2. Análisis Diario
    perfil_diario = densidad.sum(axis=0)
    dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
    dia_max_idx = perfil_diario.argmax()
    dia_min_idx = perfil_diario.argmin()

    # 3. Probabilidad Global
    minutos_ocupados = np.count_nonzero(densidad)
    prob_ocupacion = minutos_ocupados / (900 * 6)

    # 4. Datos calculados
    costo_promedio_dia = mapa_costo.mean(axis=0)
    max_costo = costo_promedio_dia.max()

    total_carga = perfil_horario.sum()
    pico_pct = (perfil_horario[idx_pico] / total_carga * 100) if total_carga > 0 else 0

    # Construcción del contenido
    contenido_partes = []

    contenido_partes.append("================================================================")
    contenido_partes.append("REPORTE ESTADÍSTICO PARA ALGORITMO DE HORARIOS")
    contenido_partes.append("Generado automáticamente")
    contenido_partes.append("================================================================\n")

    contenido_partes.append("1. MÉTRICAS GENERALES")
    contenido_partes.append("---------------------")
    contenido_partes.append(f"Total Secciones Activas: {total_secciones}")
    contenido_partes.append("Total Minutos Semanales: 5400")
    contenido_partes.append(f"% De Minutos con al menos 1 clase: {prob_ocupacion:.2%}\n")

    contenido_partes.append("2. IDENTIFICACIÓN DE CUELLOS DE BOTELLA (Peaks)")
    contenido_partes.append("-----------------------------------------------")
    contenido_partes.append(f"> Hora Crítica (Evitar asignar aquí): {hora_pico_str}")
    contenido_partes.append(f"  (Carga máxima: {perfil_horario[idx_pico]} secciones simultáneas)\n")

    contenido_partes.append(f"> Hora Valle (Ideal para rellenar):   {hora_valle_str}")
    contenido_partes.append(f"  (Carga mínima no-cero: {valle_valor} secciones)\n")

    contenido_partes.append(f"> Día más saturado: {dias[dia_max_idx]} (Carga: {perfil_diario[dia_max_idx]})")
    contenido_partes.append(f"> Día más libre:    {dias[dia_min_idx]} (Carga: {perfil_diario[dia_min_idx]})\n")

    contenido_partes.append("3. HEURÍSTICA DE COSTOS (Para Bloques de 40 min)")
    contenido_partes.append("------------------------------------------------")
    contenido_partes.append("Si tu algoritmo usa una función de coste C(d, h), usa estos factores")
    contenido_partes.append("de ponderación base por día (normalizados sobre el máximo):\n")

    for i, dia in enumerate(dias):
        factor = (costo_promedio_dia[i] / max_costo) if max_costo > 0 else 0
        contenido_partes.append(f"  - {dia:<10}: Factor de Costo {factor:.4f}")

    contenido_partes.append("\n4. RECOMENDACIÓN ALGORÍTMICA")
    contenido_partes.append("----------------------------")
    contenido_partes.append("A. Ordenamiento de Variables (MRV):")
    contenido_partes.append("   Intenta asignar primero las secciones que requieran horarios en")
    contenido_partes.append(
        f"   el día '{dias[dia_max_idx]}' alrededor de las {hora_pico_str}, ya que es el recurso más escaso.\n")

    contenido_partes.append("B. Verificación de Conflictos:")
    contenido_partes.append(f"   Al verificar choques, revisa primero el bit correspondiente a las {hora_pico_str}.")
    contenido_partes.append(f"   Estadísticamente es donde ocurre el {pico_pct:.1f}% de las colisiones.")

    contenido_final = "\n".join(contenido_partes)

    with open(ruta, 'w', encoding='utf-8') as f:
        f.write(contenido_final)

    print(f"📄 Reporte de texto guardado: {ruta}")


# ==========================================
# 5. EJECUCIÓN PRINCIPAL
# ==========================================

def ejecutar_analisis():
    carp_img, carp_txt = gestionar_carpetas()

    # 1. Obtener Matriz Maestra
    resultado = obtener_matriz_densidad_ponderada()

    if resultado is None:
        return

    densidad, total_secciones = resultado

    # 2. Generar Gráficos
    graficar_densidad_y_marginales(densidad, total_secciones, carp_img)
    graficar_probabilidad_conflicto(densidad, carp_img)

    # 3. Calcular Mapa de Fricción (Bloques 40 min)
    # Se eliminó total_secciones ya que no se usaba dentro
    mapa_costo = graficar_friccion_bloques(densidad, carp_img, bloque_min=40)

    # 4. Generar Reporte TXT
    guardar_estadisticas_txt(densidad, total_secciones, mapa_costo, carp_txt)

    print("\n✨ Proceso finalizado exitosamente.")


if __name__ == "__main__":
    ejecutar_analisis()