from typing import List, Tuple, Optional, Dict
from data.models import Sede, Carrera, Jornada, Nivel
from data.repositories.asignatura_repository import AsignaturaRepository


def mostrar_opciones_y_seleccionar(
        elementos: List[str],
        titulo: str,
        seleccion_multiple: bool = False,
        obligatorio: bool = True
) -> Optional[List[str]]:
    """
    Función genérica para mostrar opciones y permitir selección simple o múltiple

    Args:
        elementos: Lista de elementos a mostrar
        titulo: Título para mostrar
        seleccion_multiple: Si permite selección múltiple
        obligatorio: Si la selección es obligatoria

    Returns:
        Lista de elementos seleccionados o None si se cancela
    """
    if not elementos:
        print(f"No hay {titulo.lower()} disponibles.")
        return None

    print(f"\n{titulo}:")
    for i, elemento in enumerate(elementos, 1):
        print(f"{i} - {elemento}")

    while True:
        if seleccion_multiple:
            opcion = input(
                f"\nSeleccione los {titulo.lower()} por número (separados por coma, 't' para todos o 'q' para salir): ").strip()
        else:
            opcion = input(f"\nSeleccione un {titulo.lower()} por número (o 'q' para salir): ").strip()

        if opcion.lower() == 'q':
            return None

        if seleccion_multiple:
            if opcion.lower() == 't':
                seleccionados = list(elementos)
                print(f"{titulo} seleccionados: {', '.join(seleccionados)}")
                return seleccionados

            try:
                indices = [int(idx.strip()) for idx in opcion.split(',')]
                seleccionados = []

                for idx in indices:
                    if 1 <= idx <= len(elementos):
                        seleccionados.append(elementos[idx - 1])
                    else:
                        print(f"Advertencia: El número {idx} está fuera de rango")

                if seleccionados:
                    print(f"{titulo} seleccionados: {', '.join(seleccionados)}")
                    return seleccionados
                elif obligatorio:
                    print("Debe seleccionar al menos una opción válida.")
                else:
                    return []

            except ValueError:
                print("Formato inválido. Use números separados por comas.")
        else:
            if opcion.isdigit():
                idx = int(opcion) - 1
                if 0 <= idx < len(elementos):
                    seleccionado = elementos[idx]
                    print(f"{titulo[:-1]} seleccionado: {seleccionado}")
                    return [seleccionado]
                else:
                    print("Número inválido. Por favor, intente de nuevo.")
            else:
                print("Entrada inválida. Por favor, ingrese un número.")


def seleccionar_sede() -> Optional[str]:
    """
    Función para seleccionar una sede
    """
    sedes = list(Sede.objects.values_list('nombre', flat=True))
    resultado = mostrar_opciones_y_seleccionar(sedes, "SEDES DISPONIBLES", seleccion_multiple=False)
    return resultado[0] if resultado else None


def seleccionar_carrera(sede_nombre: str) -> Optional[str]:
    """
    Función para seleccionar una carrera basada en la sede
    """
    carreras = list(Carrera.objects.filter(sede__nombre=sede_nombre).values_list('nombre', flat=True))
    resultado = mostrar_opciones_y_seleccionar(carreras, f"CARRERAS DISPONIBLES EN {sede_nombre.upper()}",
                                               seleccion_multiple=False)
    return resultado[0] if resultado else None


def seleccionar_jornadas() -> Optional[List[str]]:
    """
    Función para seleccionar múltiples jornadas
    """
    jornadas = list(Jornada.objects.values_list('nombre', flat=True))
    return mostrar_opciones_y_seleccionar(jornadas, "JORNADAS DISPONIBLES", seleccion_multiple=True)


def seleccionar_niveles() -> Optional[List[str]]:
    """
    Función para seleccionar múltiples niveles
    """
    niveles = list(Nivel.objects.values_list('nombre', flat=True))
    return mostrar_opciones_y_seleccionar(niveles, "NIVELES DISPONIBLES", seleccion_multiple=True)


def menu_estructura_academica() -> Optional[Tuple[str, str, List[str], List[str]]]:
    """
    Menú principal para seleccionar la estructura académica (sede, carrera, jornadas, niveles)

    Returns:
        Tuple con (sede_elegida, carrera_elegida, jornadas_seleccionadas, niveles_seleccionados)
        o None si el usuario cancela
    """
    print("=" * 60)
    print("SISTEMA DE GESTIÓN ACADÉMICA")
    print("=" * 60)

    # Selección de sede
    sede_elegida = seleccionar_sede()
    if sede_elegida is None:
        print("Saliendo del programa.")
        return None

    # Selección de carrera
    carrera_elegida = seleccionar_carrera(sede_elegida)
    if carrera_elegida is None:
        print("Saliendo del programa.")
        return None

    # Selección de jornadas
    jornadas_seleccionadas = seleccionar_jornadas()
    if jornadas_seleccionadas is None:
        print("Saliendo del programa.")
        return None

    # Selección de niveles
    niveles_seleccionados = seleccionar_niveles()
    if niveles_seleccionados is None:
        print("Saliendo del programa.")
        return None

    # Mostrar resumen
    print("\n" + "=" * 60)
    print("RESUMEN DE ESTRUCTURA ACADÉMICA")
    print("=" * 60)
    print(f"Sede: {sede_elegida}")
    print(f"Carrera: {carrera_elegida}")
    print(f"Jornadas: {', '.join(jornadas_seleccionadas)}")
    print(f"Niveles: {', '.join(niveles_seleccionados)}")
    print("=" * 60)

    return sede_elegida, carrera_elegida, jornadas_seleccionadas, niveles_seleccionados

def menu_seleccion_asignaturas(
    sede_elegida: str,
    carrera_elegida: str,
    jornadas_seleccionadas: List[str],
    niveles_seleccionados: List[str]
) -> Optional[Tuple[List[str], Optional[str], List[str]]]:
    """
    Menú para seleccionar asignaturas (obligatorio), plan (opcional) y profesores (opcional)

    Returns:
        Tuple con (asignaturas_seleccionadas, plan_seleccionado, profesores_seleccionados)
        - asignaturas_seleccionadas: lista de NOMBRES SIMPLES de asignaturas (sin nivel)
        o None si el usuario cancela
    """
    repo = AsignaturaRepository()
    asignaturas_seleccionadas_etiquetas: List[str] = []  # lo que ve el usuario: "[Nivel X] Asignatura"
    plan_seleccionado: Optional[str] = None
    profesores_seleccionados: List[str] = []

    # Mapa: etiqueta que ve el usuario -> nombre simple de la asignatura
    etiqueta_a_nombre_asig: Dict[str, str] = {}

    print("\n" + "=" * 50)
    print("SELECCIÓN DE ASIGNATURAS, PLAN Y PROFESORES")
    print("=" * 50)

    # 1. Mostrar y seleccionar PLAN (opcional)
    planes_disponibles = repo.obtener_planes(
        sede_elegida,
        carrera_elegida,
        jornadas_seleccionadas,
        niveles_seleccionados
    )

    if planes_disponibles:
        print("\n--- PLANES DISPONIBLES (Opcional) ---")
        opciones_plan = ["No seleccionar plan (mostrar todas las asignaturas)"] + list(planes_disponibles)
        seleccion_plan = mostrar_opciones_y_seleccionar(
            opciones_plan,
            "OPCIONES DE PLAN",
            seleccion_multiple=False,
            obligatorio=False
        )

        if seleccion_plan is None:
            return None

        if seleccion_plan and seleccion_plan[0] != opciones_plan[0]:
            plan_seleccionado = seleccion_plan[0]
            print(f"Plan seleccionado: {plan_seleccionado}")
        else:
            print("No se seleccionó plan específico")

    # 2. Mostrar y seleccionar ASIGNATURAS (obligatorio)
    print("\n--- ASIGNATURAS DISPONIBLES (Obligatorio) ---")

    # Obtener asignaturas agrupadas por nivel
    if plan_seleccionado:
        asignaturas_por_nivel = repo.obtener_asignaturas_por_nivel(
            sede_elegida,
            carrera_elegida,
            jornadas_seleccionadas,
            niveles_seleccionados,
            plan=plan_seleccionado
        )
    else:
        asignaturas_por_nivel = repo.obtener_asignaturas_por_nivel(
            sede_elegida,
            carrera_elegida,
            jornadas_seleccionadas,
            niveles_seleccionados
        )

    # Aplanar para mostrar, pero dejando el nivel visible en la etiqueta
    asignaturas_disponibles: List[str] = []

    # Ejemplo de etiqueta: "[Nivel 1] Matemáticas"
    for nombre_nivel, asignaturas in asignaturas_por_nivel.items():
        for nombre_asig in asignaturas:
            etiqueta = f"[{nombre_nivel}] {nombre_asig}"
            asignaturas_disponibles.append(etiqueta)
            etiqueta_a_nombre_asig[etiqueta] = nombre_asig  # nombre simple

    asignaturas_seleccionadas_etiquetas = mostrar_opciones_y_seleccionar(
        asignaturas_disponibles,
        "ASIGNATURAS DISPONIBLES",
        seleccion_multiple=True,
        obligatorio=True
    )

    if asignaturas_seleccionadas_etiquetas is None:
        return None

    # Convertimos las etiquetas elegidas a nombres simples de asignatura
    asignaturas_seleccionadas = [
        etiqueta_a_nombre_asig.get(etiqueta, etiqueta)
        for etiqueta in asignaturas_seleccionadas_etiquetas
    ]

    # 3. Mostrar y seleccionar PROFESORES (opcional)
    print("\n--- PROFESORES DISPONIBLES (Opcional) ---")

    profesores_por_asignatura = repo.obtener_docentes_por_asignatura(
        sede_elegida,
        carrera_elegida,
        jornadas_seleccionadas,
        niveles_seleccionados,
        plan_seleccionado
    )

    # Recolectar todos los profesores únicos usando LOS NOMBRES SIMPLES
    todos_profesores = set()
    for nombre_asignatura_simple in asignaturas_seleccionadas:
        # Intentar match directo por nombre simple
        if nombre_asignatura_simple in profesores_por_asignatura:
            todos_profesores.update(profesores_por_asignatura[nombre_asignatura_simple])
        else:
            # Si no encontramos exacto, buscar por coincidencia parcial
            for key, profesores in profesores_por_asignatura.items():
                if nombre_asignatura_simple in key:
                    todos_profesores.update(profesores)

    if todos_profesores:
        profesores_lista = sorted(list(todos_profesores))
        opciones_profesores = ["No seleccionar profesores específicos"] + profesores_lista

        seleccion_profesores = mostrar_opciones_y_seleccionar(
            opciones_profesores,
            "PROFESORES DISPONIBLES",
            seleccion_multiple=True,
            obligatorio=False
        )

        if seleccion_profesores is None:
            return None

        if seleccion_profesores and seleccion_profesores[0] != opciones_profesores[0]:
            profesores_seleccionados = seleccion_profesores
            print(f"Profesores seleccionados: {', '.join(profesores_seleccionados)}")
        else:
            print("No se seleccionaron profesores específicos")
    else:
        print("No hay profesores disponibles para las asignaturas seleccionadas.")

    # Resumen final (mostramos los nombres simples, sin nivel)
    print("\n" + "=" * 50)
    print("RESUMEN DE SELECCIÓN")
    print("=" * 50)
    print(f"Sede: {sede_elegida}")
    print(f"Carrera: {carrera_elegida}")
    print(f"Jornadas: {', '.join(jornadas_seleccionadas)}")
    print(f"Niveles: {', '.join(niveles_seleccionados)}")
    print(f"Plan: {plan_seleccionado or 'No seleccionado'}")
    print(f"Asignaturas: {', '.join(asignaturas_seleccionadas)}")
    print(f"Profesores: {', '.join(profesores_seleccionados) if profesores_seleccionados else 'No seleccionados'}")
    print("=" * 50)

    # ⬅️ IMPORTANTE: devolvemos NOMBRES SIMPLES de asignaturas
    return asignaturas_seleccionadas, plan_seleccionado, profesores_seleccionados


def menu_principal():
    """
    Función principal que orquesta todo el flujo de menús
    """
    print("BIENVENIDO AL SISTEMA DE GESTIÓN ACADÉMICA")

    # Menú de estructura académica
    resultado_estructura = menu_estructura_academica()

    if resultado_estructura is None:
        return

    sede_elegida, carrera_elegida, jornadas_seleccionadas, niveles_seleccionados = resultado_estructura

    # Menú de selección de asignaturas, plan y profesores
    resultado_asignaturas = menu_seleccion_asignaturas(
        sede_elegida, carrera_elegida, jornadas_seleccionadas, niveles_seleccionados
    )

    if resultado_asignaturas is None:
        print("Proceso cancelado por el usuario")
        return

    asignaturas, plan, profesores = resultado_asignaturas

    # --- NUEVO: obtener siglas de las asignaturas seleccionadas ---
    repo = AsignaturaRepository()
    siglas_por_nombre = repo.obtener_siglas_para_asignaturas(
        sede_nombre=sede_elegida,
        carrera_nombre=carrera_elegida,
        jornadas_nombres=jornadas_seleccionadas,
        niveles_nombres=niveles_seleccionados,
        nombres_asignaturas=asignaturas,
        plan=plan
    )

    # Lista de siglas alineada con la lista de asignaturas
    siglas_asignaturas = [
        siglas_por_nombre.get(nombre, "") for nombre in asignaturas
    ]

    print("\n¡PROCESO COMPLETADO EXITOSAMENTE!")
    print("Todos los datos han sido seleccionados correctamente.")
    print(f"Asignaturas: {', '.join(asignaturas)}")
    print(f"Siglas: {', '.join(siglas_asignaturas)}")

    # Aquí puedes retornar todos los datos seleccionados para su uso posterior
    return {
        'sede': sede_elegida,
        'carrera': carrera_elegida,
        'jornadas': jornadas_seleccionadas,
        'niveles': niveles_seleccionados,
        'asignaturas': asignaturas,          # nombres
        'sigla': siglas_asignaturas,         # ⬅️ NUEVA CLAVE
        'plan': plan,
        'profesores': profesores
    }


# Función de conveniencia para ejecutar desde otros módulos
def ejecutar_menu():
    """
    Función para ejecutar el menú completo desde otros módulos
    """
    return menu_principal()