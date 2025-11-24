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
from data.repositories.seccion_repository import SeccionRepository as SR, SeccionRepository
from data.models import *
from django.db.models import Q
from collections import defaultdict
from statistics import mean, fmean, median, median_low, median_high, multimode
from statistics import variance, stdev
from statistics import geometric_mean, harmonic_mean
import numpy as np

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
                    Salir = True  # Salir después de seleccionar la carrera
                else:
                    print("Número de carrera inválido. Por favor, intente de nuevo.")

        else:
            print("Número inválido. Por favor, intente de nuevo.")


print(f"sede seleccionada: {sede_elegida}")
print(f"carrera seleccionada: {carrera_elegida}")

dict_asignaturas = dict()
todas_las_asignaturas = SR().obtener_con_horarios(sede_elegida, carrera_elegida, None, None, None, ["1","2","3","4"])
id_unicos_estructuras = set()
for asignatura in todas_las_asignaturas:
    print(f"Asignatura: {asignatura}")
    id_unicos_estructuras.add(asignatura["estructura_id"])
    dict_asignaturas[asignatura["asignatura_codigo"]] = dict(plan=asignatura["plan_codigo"], secciones=[asignatura["seccion_codigo"]])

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

dict_num_conflictos = dict()
id_max = 0
for id, lista_conflictos in dict_conflictos.items():
    dict_num_conflictos[id] = len(lista_conflictos)


"""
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
