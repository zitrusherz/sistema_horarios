from typing import List, Dict, Optional, Union, Set
from django.db.models import F, QuerySet
from data.models import Asignatura, Seccion
from data.repositories.base import BaseRepository


class AsignaturaRepository(BaseRepository):
    """
    Repositorio encargado de la lógica de negocio y acceso a datos para Asignaturas.
    Desglosa la información de planificación académica (planes, asignaturas y docentes).
    """
    model = Asignatura

    def _get_secciones_filtradas(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str]
    ) -> QuerySet:
        """
        Método privado auxiliar para obtener el QuerySet base de Secciones
        filtrado por la estructura académica.
        """
        return Seccion.objects.filter(
            plan_asignatura__plan_estudio__carrera__sede__nombre=sede_nombre,
            plan_asignatura__plan_estudio__carrera__nombre=carrera_nombre,
            jornada__nombre__in=jornadas_nombres,
            nivel__nombre__in=niveles_nombres,
            activa=True
        )

    def obtener_planes(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str]
    ) -> List[str]:
        """
        Retorna una lista con los códigos de los planes de estudio encontrados.
        """
        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )
        # Usamos distinct para traer códigos únicos
        planes = qs.values_list(
            'plan_asignatura__plan_estudio__codigo', flat=True
        ).distinct()

        return sorted(list(planes))

    def obtener_asignaturas(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str],
            plan: Optional[str] = None
    ) -> Union[List[str], Dict[str, List[str]]]:
        """
        Obtiene los nombres de las asignaturas.

        - Si se entrega 'plan': Retorna lista de asignaturas [ 'Matemáticas', ... ].
        - Si NO se entrega 'plan': Retorna diccionario { 'PLAN-2010': ['Matemáticas', ...], ... }.
        """
        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )

        if plan:
            # Caso 1: Plan específico -> Retorna Lista
            qs = qs.filter(plan_asignatura__plan_estudio__codigo=plan)
            nombres = qs.values_list(
                'plan_asignatura__asignatura__nombre', flat=True
            ).distinct()
            return sorted(list(nombres))

        else:
            # Caso 2: Sin plan -> Retorna Diccionario agrupado por plan
            data = qs.values(
                codigo_plan=F('plan_asignatura__plan_estudio__codigo'),
                nombre_asig=F('plan_asignatura__asignatura__nombre')
            ).distinct()

            agrupacion = {}
            for item in data:
                p_code = item['codigo_plan']
                asig = item['nombre_asig']

                if p_code not in agrupacion:
                    agrupacion[p_code] = []
                agrupacion[p_code].append(asig)

            # Ordenamos las listas internas alfabéticamente
            for p_code in agrupacion:
                agrupacion[p_code].sort()

            return agrupacion

    def obtener_docentes_por_asignatura(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str],
            plan: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """
        Obtiene un diccionario con la asignatura como clave y los docentes como valor.

        - Si se entrega 'plan': Clave es "Nombre Asignatura".
        - Si NO se entrega 'plan': Clave es "Nombre Asignatura (Plan)".
        """
        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )

        if plan:
            # Filtramos por el plan específico
            qs = qs.filter(plan_asignatura__plan_estudio__codigo=plan)

        # Obtenemos los datos necesarios
        data = qs.values(
            nombre_asig=F('plan_asignatura__asignatura__nombre'),
            codigo_plan=F('plan_asignatura__plan_estudio__codigo'),
            nombre_docente=F('docente')
        ).distinct()

        resultado: Dict[str, Set[str]] = {}

        for item in data:
            docente = item['nombre_docente']
            if not docente:
                continue

            nombre_asig = item['nombre_asig']
            codigo_plan = item['codigo_plan']

            # Definimos la clave según si se especificó el plan o no
            if plan:
                key = nombre_asig
            else:
                key = f"{nombre_asig} ({codigo_plan})"

            if key not in resultado:
                resultado[key] = set()

            resultado[key].add(docente)

        # Convertimos los sets a listas ordenadas para el retorno final
        return {k: sorted(list(v)) for k, v in resultado.items()}

    def obtener_asignaturas_por_nivel(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str],
            plan: Optional[str] = None
    ) -> Dict[str, List[str]]:
        """
        Obtiene un diccionario agrupando las asignaturas por nivel.

        Args:
            plan (Optional[str]): Filtro opcional por código de plan.

        Returns:
            Dict[str, List[str]]: { 'Nivel 1': ['Matemáticas', 'Lenguaje'], ... }
        """
        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )

        if plan:
            qs = qs.filter(plan_asignatura__plan_estudio__codigo=plan)

        # Obtenemos solo los campos necesarios: nombre del nivel y nombre de la asignatura
        data = qs.values(
            nombre_nivel=F('nivel__nombre'),
            nombre_asig=F('plan_asignatura__asignatura__nombre')
        ).distinct()

        agrupacion: Dict[str, List[str]] = {}

        for item in data:
            nivel = item['nombre_nivel']
            asig = item['nombre_asig']

            if nivel not in agrupacion:
                agrupacion[nivel] = []

            # Solo agregamos si no existe ya en la lista (aunque distinct ayuda,
            # la lista python nos permite ordenar)
            if asig not in agrupacion[nivel]:
                agrupacion[nivel].append(asig)

        # Ordenamos las listas de asignaturas alfabéticamente
        for nivel in agrupacion:
            agrupacion[nivel].sort()

        return agrupacion

    def obtener_siglas_asignaturas(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str],
            plan: Optional[str] = None
    ) -> Union[List[str], Dict[str, List[str]]]:
        """
        Obtiene las SIGLAS de las asignaturas.

        - Si se entrega 'plan':
            Retorna lista de siglas: [ 'MAT101', 'PROG101', ... ]

        - Si NO se entrega 'plan':
            Retorna diccionario agrupado por plan:
            {
                'PLAN-2010': ['MAT101', 'LEN101', ...],
                'PLAN-2020': ['FIS101', 'PROG101', ...],
                ...
            }
        """
        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )

        if plan:
            # Caso 1: Plan específico -> Retorna lista de siglas
            qs = qs.filter(plan_asignatura__plan_estudio__codigo=plan)
            siglas = qs.values_list(
                'plan_asignatura__asignatura__sigla', flat=True
            ).distinct()
            return sorted(list(siglas))

        else:
            # Caso 2: Sin plan -> Retorna diccionario agrupado por plan
            data = qs.values(
                codigo_plan=F('plan_asignatura__plan_estudio__codigo'),
                sigla_asig=F('plan_asignatura__asignatura__sigla')
            ).distinct()

            agrupacion: Dict[str, List[str]] = {}

            for item in data:
                p_code = item['codigo_plan']
                sigla = item['sigla_asig']

                if p_code not in agrupacion:
                    agrupacion[p_code] = []

                agrupacion[p_code].append(sigla)

            # Ordenamos las listas internas alfabéticamente
            for p_code in agrupacion:
                agrupacion[p_code].sort()

            return agrupacion

    def obtener_siglas_para_asignaturas(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            jornadas_nombres: List[str],
            niveles_nombres: List[str],
            nombres_asignaturas: List[str],
            plan: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Dado el contexto académico y una lista de nombres de asignaturas,
        retorna un diccionario { 'Nombre Asignatura': 'SIGLA' }.

        Solo incluye las asignaturas que aparezcan en nombres_asignaturas.
        """
        if not nombres_asignaturas:
            return {}

        qs = self._get_secciones_filtradas(
            sede_nombre, carrera_nombre, jornadas_nombres, niveles_nombres
        )

        if plan:
            qs = qs.filter(plan_asignatura__plan_estudio__codigo=plan)

        qs = qs.filter(
            plan_asignatura__asignatura__nombre__in=nombres_asignaturas
        )

        data = qs.values(
            nombre_asig=F('plan_asignatura__asignatura__nombre'),
            sigla_asig=F('plan_asignatura__asignatura__sigla')
        ).distinct()

        resultado: Dict[str, str] = {}

        for item in data:
            nombre = item['nombre_asig']
            sigla = item['sigla_asig']

            # Si por algún motivo hay duplicados, nos quedamos con la primera
            if nombre not in resultado:
                resultado[nombre] = sigla

        return resultado
