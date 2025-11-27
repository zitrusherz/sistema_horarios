import os
import django

# Ajusta 'mi_proyecto.settings' al nombre de tu proyecto
# (el directorio que contiene tu archivo settings.py)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sistema_horarios.settings')

# Carga la configuración de Django
print("Cargando entorno de Django...")
django.setup()
print("¡Entorno cargado!")


from estrategia_optimizacion import EstrategiaOptimizacion
from data.repositories.seccion_repository import SeccionRepository as SR
from data.models import *
from django.db.models import Q
from collections import defaultdict

class MinimizarVentana(EstrategiaOptimizacion):
    #TODO: Implementar los métodos de la interfaz

    def optimizar(self, horarios):
        pass

    def calcular(self, horarios):
        pass

    def nombre(self) -> str:
        return "Minimizar Ventanas"


Salir = False
sede_elegida = ''
carrera_elegida = ''
jornada_seleccionada = ''
while not Salir:
    sede_elegida = ''
    carrera_elegida = ''
    print("Estas son las sedes disponibles:")
    sedes = Sede.objects.values_list('nombre', flat=True)
    count = 0
    for sede in sedes:
        print(f"{count + 1} - {sede}")
        count += 1
    opcion = input("Seleccione una sede por número (o 'q' para salir): ")

    if opcion.lower() == "q":
        Salir = True
        print("Saliendo del programa.")
    elif opcion.isnumeric():
        indice = int(opcion) - 1
        if 0 <= indice < len(sedes):
            sede_seleccionada = sedes[indice]
            print(f"Ha seleccionado la sede: {sede_seleccionada}")
            sede_elegida = sedes[indice]
            carreras = Carrera.objects.filter(sede__nombre=sede_elegida).values_list('nombre', flat=True)
            print("Carreras disponibles en esta sede:")

            count = 0
            for carrera in carreras:
                print(f"{count + 1} - {carrera}")
                count += 1

            opcion_carrera = input("Seleccione una carrera por número (o 'q' para salir): ")

            if opcion_carrera.lower() == "q":
                Salir = True
                print("Saliendo del programa.")
            elif opcion_carrera.isnumeric():
                indice_carrera = int(opcion_carrera) - 1
                if 0 <= indice_carrera < len(carreras):
                    carrera_seleccionada = carreras[indice_carrera]
                    print(f"Ha seleccionado la carrera: {carrera_seleccionada}")
                    carrera_elegida = carreras[indice_carrera]
                else:
                    print("Número de carrera inválido. Por favor, intente de nuevo.")

            jornadas = Jornada.objects.values_list('nombre', flat=True)
            print("Jornadas disponibles en esta carrera:")
            for jornada in jornadas:
                print(f"- {jornada}")

            opcion_jornada = input("Seleccione una jornada por nombre (o 'q' para salir): ")

            if opcion_jornada.lower() == "q":
                Salir = True
                print("Saliendo del programa.")
            elif opcion_jornada.isnumeric():
                indice_jornada = int(opcion_jornada) - 1
                if 0 <= indice_jornada < len(jornadas):
                    jornada_seleccionada = [jornadas[indice_jornada]]

                    print(f"Ha seleccionado la jornada: {jornada_seleccionada}")
                    Salir = True  # Salir después de seleccionar la jornada
                else:
                    print("Nombre de jornada inválido. Por favor, intente de nuevo.")



        else:
            print("Número inválido. Por favor, intente de nuevo.")


print(f"sede seleccionada: {sede_elegida}")
print(f"carrera seleccionada: {carrera_elegida}")
print(f"jornada seleccionada: {jornada_seleccionada}")

dict_planes = {}  # { plan: { sigla: { secciones: ... } } }
dict_estructura = {}  # { id: { datos_planos ... } }
dict_nombres_asignaturas = {}  # { sigla: nombre }

set_sigla_nombre = set()
# Diccionarios "Índice" (Lo que pediste ahora)
dict_resumen_plan = {}  # { plan: { sigla : [lista_secciones_estructuras] } } (secciones con estructura en una tupla)
dict_estructura_secciones_lista = defaultdict(list)  # { estructura_id : [lista_secciones] }

id_unicos_estructuras = set()

todas_las_asignaturas = SR().obtener_con_horarios(
    sede_elegida, carrera_elegida, None, None, jornada_seleccionada, ["1", "2", "3", "4"]
)

# ==========================================
# 2. PROCESAMIENTO (Bucle Único)
# ==========================================

for fila in todas_las_asignaturas:
    sigla = fila["asignatura_sigla"]
    plan = fila["plan_codigo"]
    seccion = fila["seccion_codigo"]
    estructura_id = fila["estructura_id"]
    nombre_asig = fila["asignatura_nombre"]
    set_sigla_nombre.add((sigla, nombre_asig))
    id_unicos_estructuras.add(estructura_id)

    # A) Llenado de Nombre (Simple)
    dict_nombres_asignaturas[sigla] = nombre_asig

    # -------------------------------------------------------
    # B) NUEVO: Dict Resumen Plan {plan: {sigla: [secciones]}}
    # -------------------------------------------------------
    if plan not in dict_resumen_plan:
        dict_resumen_plan[plan] = {}

    if sigla not in dict_resumen_plan[plan]:
        dict_resumen_plan[plan][sigla] = []

    # IMPORTANTE: Verificamos si la sección ya está para no repetirla
    # (porque el bucle corre por horario, no por sección única)
    lista_secciones_resumen = dict_resumen_plan[plan][sigla]
    if seccion not in lista_secciones_resumen:
        seccion_estructura = (seccion, estructura_id)
        lista_secciones_resumen.append(seccion_estructura)

    # -------------------------------------------------------
    # C) NUEVO: Dict Estructura -> Lista Secciones
    # -------------------------------------------------------
    # Usamos la lista asociada al ID.
    lista_sec_estructura = dict_estructura_secciones_lista[estructura_id]

    # Igual que arriba, evitamos duplicados si vienen varios horarios
    if seccion not in lista_sec_estructura:
        lista_sec_estructura.append(seccion)

    # -------------------------------------------------------
    # D) Lógica Principal (Datos completos)
    # -------------------------------------------------------

    # --- Estructura Jerárquica ---
    if plan not in dict_planes:
        dict_planes[plan] = {}

    asignaturas_del_plan = dict_planes[plan]
    if sigla not in asignaturas_del_plan:
        asignaturas_del_plan[sigla] = {"secciones": {}}

    secciones_asig = asignaturas_del_plan[sigla]["secciones"]

    if seccion not in secciones_asig:
        secciones_asig[seccion] = {
            "estructura_id": estructura_id,
            "horarios": [],
            "conflictos_ids": set(),
        }

    secciones_asig[seccion]["horarios"].append({
        "dia": fila["dia_nombre"],
        "hora_inicio": fila["hora_inicio"],
        "hora_fin": fila["hora_fin"],
        "inicio_minutos_semanales": fila["inicio_minutos_semanales"],
        "fin_minutos_semanales": fila["fin_minutos_semanales"],
        "docente": fila["docente"],
        "jornada": fila["jornada_nombre"],
        "nivel": fila["nivel_nombre"],
    })

    # --- Estructura Plana ---
    if estructura_id not in dict_estructura:
        dict_estructura[estructura_id] = {
            "sigla": sigla,
            "seccion": seccion,
            "plan": plan,
            "horarios": [],
            "conflictos_ids": set(),
        }

    dict_estructura[estructura_id]["horarios"].append({
        "dia": fila["dia_nombre"],
        "hora_inicio": fila["hora_inicio"],
        "hora_fin": fila["hora_fin"],
    })

# ==========================================
# 3. CONFLICTOS
# ==========================================

conflictos_ids = ConflictoEstructura.objects.filter(
    Q(estructura_a_id__in=id_unicos_estructuras) |
    Q(estructura_b_id__in=id_unicos_estructuras)
).values_list('estructura_a_id', 'estructura_b_id')

dict_conflictos_por_estructura = defaultdict(set)

for a, b in conflictos_ids:
    if a in id_unicos_estructuras: dict_conflictos_por_estructura[a].add(b)
    if b in id_unicos_estructuras: dict_conflictos_por_estructura[b].add(a)

# Propagación usando los nuevos índices para demostrar su utilidad (Opcional)
# Ojo: Aquí mantengo tu lógica original de propagación que es correcta.

for plan, asignaturas in dict_planes.items():
    for sigla, info_asig in asignaturas.items():
        for cod_seccion, info_seccion in info_asig["secciones"].items():
            eid = info_seccion["estructura_id"]
            if eid in dict_conflictos_por_estructura:
                info_seccion["conflictos_ids"] = dict_conflictos_por_estructura[eid]

for eid, info_e in dict_estructura.items():
    if eid in dict_conflictos_por_estructura:
        info_e["conflictos_ids"] = dict_conflictos_por_estructura[eid]



def mostrar_n_registros(datos, n = 10):
    count = 0
    if isinstance(datos, dict):
        for key, value in datos.items():
            print(f"{key}:\n {value}")
            count += 1
            if count >= n:
                break
    elif isinstance(datos, list):
        for item in datos:
            print(item)
            count += 1
            if count >= n:
                break
    else:
        for item in datos:
            print(item)
            count += 1
            if count >= n:
                break


def obtener_una_seccion_por_asignatura_compatibles(dicc_secciones: dict, omitir_secciones: set = None, omitir_asignaturas: set = None):
    resultado = {}
    if omitir_secciones is None:
        omitir_secciones = set()
    if omitir_asignaturas is None:
        omitir_asignaturas = set()

    for plan, asignaturas in dicc_secciones.items():
        if plan not in resultado:
            resultado[plan] = {}
        for sigla, secciones in asignaturas.items():

            if sigla in omitir_asignaturas:
                continue  # Ya tenemos una sección para esta asignatura

            for seccion in secciones:
                # Verificar si la sección está en las secciones a omitir
                if seccion not in omitir_secciones:
                    resultado[plan][sigla] = seccion
                    break  # Salir del bucle interno una vez que encontramos una sección compatible

    return resultado

def son_compatibles(estructura, set_conflictos):
    if set_conflictos:

        return estructura in set_conflictos

    return True

def unir_conflictos(estructura_a, estructura_b, dict_conflictos):
    conflictos = set()
    conflictos.add(dict_conflictos[estructura_a]["conflictos_ids"])
    conflictos.add(dict_conflictos[estructura_b]["conflictos_ids"])
    return conflictos

def obtener_conflictos_estructura(estructura, dict_conflictos):
    conflictos = set()
    conflictos.add(dict_conflictos[estructura]["conflictos_ids"])
    return conflictos

def encontrar_horarios():
    pass

def backtracking_test():
    pass

def crear_lista_opciones_secciones(dict_resumen_plan: dict, plan: str, asignaturas_escogidas: list):
    """Crea una lista de opciones de secciones para las asignaturas escogidas.

    Retorna una estructura de lista de listas de tuplas:
    [
        # Asignatura 0: [(Codigo, ID_Estructura), (Codigo, ID_Estructura), ...]
        [('ASY4131-002D', 822), ('ASY4131-003D', 823)],

        # Asignatura 1
        [('BDY1101-001D', 851)],

        # Asignatura 2
        [('MAT001-001', 101), ('MAT001-002', 102), ('MAT001-003', 103)]
    ]


    """



    if not isinstance(dict_resumen_plan, dict):
        raise TypeError("Se necesita un diccionario como primer argumento.")
    if not isinstance(plan, str):
        raise TypeError("El plan debe ser una cadena de texto.")
    if not isinstance(asignaturas_escogidas, list) or not all(isinstance(asig, str) for asig in asignaturas_escogidas):        raise TypeError("Las asignaturas escogidas deben ser una lista de strings.")
    if plan not in dict_resumen_plan:
        raise ValueError(f"El plan '{plan}' no existe en el diccionario proporcionado.")

    asignaturas_del_plan = dict_resumen_plan[plan]
    lista_opciones = []
    for sigla in asignaturas_escogidas:
        if sigla not in asignaturas_del_plan:
            raise ValueError(f"La asignatura '{sigla}' no existe en el plan '{plan}'.")
        secciones = asignaturas_del_plan[sigla]
        lista_opciones.append(secciones)

    return lista_opciones


mostrar_n_registros(todas_las_asignaturas)
mostrar_n_registros(dict_conflictos_por_estructura)
print(f"Conjunto de siglas y nombres de asignaturas: {set_sigla_nombre}")






"""for asignatura in todas_las_asignaturas: 
    print(f"Asignatura: {asignatura}")
    id_unicos_estructuras.add(asignatura["estructura_id"])
    dict_asignaturas[asignatura["asignatura_sigla"]] = dict(plan=asignatura["plan_codigo"], secciones=[asignatura["seccion_codigo"]])

conflictos_agrupados = defaultdict(list)
print(f"numero de estructuras unicas: {len(id_unicos_estructuras)}")
conflictos = ConflictoEstructura.objects.filter(
    Q(estructura_a_id__in=id_unicos_estructuras) | Q(estructura_b_id__in=id_unicos_estructuras)
)

count = 0
for conflicto in conflictos:
    # ¿Cuál de los dos es el ID que ya teníamos?
    if conflicto.estructura_a_id in id_unicos_estructuras:
        conflictos_agrupados[conflicto.estructura_a_id].append(conflicto)

    # ¿Y si el conflicto es al revés?
    if conflicto.estructura_b_id in id_unicos_estructuras:
        # Evitar duplicados si es (A vs A)
        if conflicto.estructura_a_id != conflicto.estructura_b_id:
            conflictos_agrupados[conflicto.estructura_b_id].append(conflicto)

lista_dict_conflictos = []
dict_conflictos = {}

for conflicto in conflictos:
    if conflicto.estructura_a_id == conflicto.estructura_b_id:
        continue  # Saltar conflictos de la misma estructura
    dict_conflictos[conflicto.estructura_a_id] = set()

for conflicto in conflictos:
    dict_conflictos[conflicto.estructura_a_id].add(conflicto.estructura_b_id)
"""



"""

from statistics import mean, fmean, median, median_low, median_high, multimode
from statistics import variance, stdev
from statistics import geometric_mean, harmonic_mean
import numpy as np

min_conflictos = dict()
max_conflictos = dict()
promedio_arit = 0
promedio_geo = 0
promedio_har = 0
promedio_arit_f = 0
desviacion_std = 0
varianza = 0
mediana = 0
mediana_low = 0
mediana_high = 0
moda = 0
deciles = 0

lista_num_conflictos = [values for values in dict_num_conflictos.values()]
if lista_num_conflictos:
    promedio_arit = mean(lista_num_conflictos)
    promedio_arit_f = fmean(lista_num_conflictos)
    promedio_geo = geometric_mean(lista_num_conflictos)
    promedio_har = harmonic_mean(lista_num_conflictos)
    desviacion_std = stdev(lista_num_conflictos)
    varianza = variance(lista_num_conflictos)
    mediana = median(lista_num_conflictos)
    mediana_low = median_low(lista_num_conflictos)
    mediana_high = median_high(lista_num_conflictos)
    moda = multimode(lista_num_conflictos)
    deciles = np.quantile(lista_num_conflictos, q=np.linspace(0.01, 0.99, 99))

minimo_actual = None
maximo_actual = None
for id, num_conflictos in dict_num_conflictos.items():

    if minimo_actual is None and maximo_actual is None:
        minimo_actual = num_conflictos
        maximo_actual = num_conflictos
        min_conflictos['minimos'] = {id: num_conflictos}
        max_conflictos['maximos'] = {id: num_conflictos}

    if minimo_actual > num_conflictos:
        minimo_actual = num_conflictos
        min_conflictos['minimos'] = {id: num_conflictos}
    elif minimo_actual == num_conflictos:
        min_conflictos['minimos'][id] = num_conflictos
    if maximo_actual < num_conflictos:
        maximo_actual = num_conflictos
        max_conflictos['maximos'] = {id: num_conflictos}
    elif maximo_actual == num_conflictos:
        max_conflictos['maximos'][id] = num_conflictos

"""


"""sedes = Sede.objects.values_list('nombre', flat=True)
carreras = Carrera.objects.values_list('nombre', flat=True)
for sede in sedes:
    print(sede)

ant_varas = sedes[1]

consulta = SeccionRepository()"""
