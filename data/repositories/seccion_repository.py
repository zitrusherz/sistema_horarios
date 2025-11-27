import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sistema_horarios.settings') # Ya lo cambiaste, ¡perfecto!
django.setup()

from data.models import Seccion, HorarioSeccion, ConflictoEstructura
from django.db.models import F, QuerySet, Q, Subquery

from data.repositories.base import BaseRepository
from typing import Optional, List




class SeccionRepository(BaseRepository):
    """Repositorio para gestionar las operaciones del modelo Seccion."""
    model = Seccion


    # ... (dentro de tu clase SeccionRepository) ...

    def obtener_con_horarios(
            self,
            sede_nombre: Optional[str] = None,
            carrera_nombre: Optional[str] = None,
            asignatura_texto: Optional[str] = None,
            docente_nombre: Optional[str] = None,

            # --- NUEVOS PARÁMETROS ---
            # Aceptamos una LISTA de strings (nombres)
            jornada_nombres: Optional[List[str]] = None,
            nivel_nombres: Optional[List[str]] = None

    ) -> QuerySet:
        """
        Obtiene un listado "plano" de bloques de horario, aplicando
        filtros de búsqueda opcionales (AND).

        - 'jornada_nombres' y 'nivel_nombres' aceptan listas
          para filtrar (ej. ['Diurna', 'Vespertina']).
        """

        # --- 1. Empezar con la consulta base ---
        query = HorarioSeccion.objects.filter(
            docente=F('seccion__docente')
        )

        # --- 2. Preparar los filtros DE BÚSQUEDA ---
        filtros_and = {}
        filtros_q = Q()

        if sede_nombre:
            filtros_and['seccion__plan_asignatura__plan_estudio__carrera__sede__nombre__icontains'] = sede_nombre

        if carrera_nombre:
            filtros_and['seccion__plan_asignatura__plan_estudio__carrera__nombre__icontains'] = carrera_nombre

        if docente_nombre:
            filtros_and['docente__icontains'] = docente_nombre

        # --- LÓGICA DE FILTRO PARA LISTAS (0 o varios) ---
        # 'if jornada_nombres:' se encarga del caso "0"
        # (si es None o [], no se aplica el filtro)

        if jornada_nombres:
            # Usamos el lookup '__in' para buscar en la lista
            filtros_and['seccion__jornada__nombre__in'] = jornada_nombres

        if nivel_nombres:
            filtros_and['seccion__nivel__nombre__in'] = nivel_nombres
        # ---------------------------------------------------

        if asignatura_texto:
            filtros_q &= (
                    Q(seccion__plan_asignatura__asignatura__sigla__iexact=asignatura_texto) |
                    Q(seccion__plan_asignatura__asignatura__nombre__icontains=asignatura_texto)
            )

        # --- 3. Aplicar filtros de búsqueda y optimizar ---
        query = query.filter(**filtros_and).filter(filtros_q).select_related(
            'dia_semana',
            'seccion__estructura_horario',
            'seccion__plan_asignatura__asignatura',
            'seccion__plan_asignatura__plan_estudio__carrera__sede',

            # ¡Optimizar! Añadimos los joins que usamos en los filtros
            'seccion__jornada',
            'seccion__nivel'
        )

        # --- 4. Annotate y Values ---
        # (Añadimos jornada y nivel a la salida, ya que los tenemos)

        return query.annotate(
            sede_nombre=F('seccion__plan_asignatura__plan_estudio__carrera__sede__nombre'),
            carrera_nombre=F('seccion__plan_asignatura__plan_estudio__carrera__nombre'),
            plan_codigo=F('seccion__plan_asignatura__plan_estudio__codigo'),
            asignatura_nombre=F('seccion__plan_asignatura__asignatura__nombre'),
            asignatura_sigla=F('seccion__plan_asignatura__asignatura__sigla'),
            estructura_id=F('seccion__estructura_horario__id'),
            seccion_codigo=F('seccion__codigo_seccion'),
            dia_nombre=F('dia_semana__nombre'),

            # --- NUEVOS CAMPOS EN EL SELECT ---
            jornada_nombre=F('seccion__jornada__nombre'),
            nivel_nombre=F('seccion__nivel__nombre')

        ).values(
            # Lista final.
            'sede_nombre', 'carrera_nombre', 'plan_codigo',
            'asignatura_nombre', 'asignatura_sigla', 'estructura_id',
            'seccion_codigo', 'dia_nombre', 'hora_inicio', 'hora_fin',
            'inicio_minutos_semanales', 'fin_minutos_semanales',
            'docente',

            # --- NUEVOS CAMPOS EN EL SELECT ---
            'jornada_nombre',
            'nivel_nombre'

        ).order_by(
            'seccion_codigo', 'inicio_minutos_semanales'
        )



    def obtener_estructuras_de_secciones(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            asignatura_texto: str,
            plan_codigo: Optional[str] = None
    ) -> QuerySet:
        """
        Busca secciones que coincidan con sede, carrera y asignatura,
        y devuelve un listado plano con los IDs y bitsets de sus
        estructuras de horario.

        Ignora secciones que aún no tengan una estructura asignada.
        """

        # --- 1. Preparar filtros de búsqueda ---

        # Filtros AND
        filtros_and = {
            'plan_asignatura__plan_estudio__carrera__sede__nombre__icontains': sede_nombre,
            'plan_asignatura__plan_estudio__carrera__nombre__icontains': carrera_nombre,

            # ¡Importante! Ignoramos secciones que no tengan
            # una estructura asignada, ya que no nos sirven.
            'estructura_horario__isnull': False
        }

        # Filtro opcional de plan de estudio
        if plan_codigo:
            filtros_and['plan_asignatura__plan_estudio__codigo__iexact'] = plan_codigo

        # Filtro OR para asignatura (sigla O nombre)
        filtro_q_asignatura = Q(
            Q(plan_asignatura__asignatura__sigla__iexact=asignatura_texto) |
            Q(plan_asignatura__asignatura__nombre__icontains=asignatura_texto)
        )

        # --- 2. Construir la consulta ---

        # Empezamos desde Seccion (self.model)
        query = self.model.objects.filter(
            **filtros_and
        ).filter(
            filtro_q_asignatura
        ).select_related(
            # ¡Optimizar! Traemos las tablas que necesitamos
            'estructura_horario',
            'plan_asignatura__asignatura'  # Para contexto
        )

        # --- 3. Annotate y Values (La Carga Útil) ---
        # Aplanamos la respuesta para devolver solo lo necesario

        return query.annotate(
            # Datos de la Estructura (Lo que pediste)
            estructura_id=F('estructura_horario__id'),
            estructura_bitset=F('estructura_horario__bitset_comprimido'),

            # (Probablemente también quieras el id_unico para
            # identificar estructuras idénticas)
            estructura_id_unico=F('estructura_horario__id_unico'),

            # Datos de la Sección (Contexto)
            seccion_id=F('id'),

            # Datos de la Asignatura (Contexto)
            asignatura_sigla=F('plan_asignatura__asignatura__sigla')

        ).values(
            # Lista final de campos
            'seccion_id',
            'codigo_seccion',  # Campo original del modelo Seccion
            'estructura_id',
            'estructura_bitset',
            'estructura_id_unico',
            'asignatura_sigla'
        ).distinct()  # Añadimos distinct para asegurar resultados únicos

    def buscar_sin_conflicto(
            self,
            sede_nombre: str,
            carrera_nombre: str,
            estructura_ids_carro: List[int],
            plan_codigo: Optional[str] = None
    ) -> QuerySet:
        """
        Busca Secciones (objetos de modelo) que están disponibles
        para un alumno, cumpliendo dos condiciones:

        1. Pertenecen al contexto académico (sede, carrera, plan).
        2. No tienen conflictos con las estructuras ya seleccionadas.

        Args:
            sede_nombre: Nombre de la sede (obligatorio).
            carrera_nombre: Nombre de la carrera (obligatorio).
            estructura_ids_carro: Lista de IDs (PKs) de EstructuraHorario
                                  que el usuario ya tiene.
            plan_codigo: Código del plan de estudio (opcional).
        """

        # --- 1. Definir el "Universo" de Secciones ---
        # Filtramos primero por el contexto del alumno

        filtros_and = {
            'plan_asignatura__plan_estudio__carrera__sede__nombre__icontains': sede_nombre,
            'plan_asignatura__plan_estudio__carrera__nombre__icontains': carrera_nombre,
            'activa': True  # Asumimos que solo queremos secciones activas
        }

        if plan_codigo:
            filtros_and['plan_asignatura__plan_estudio__codigo__iexact'] = plan_codigo

        # Este es nuestro "universo" de secciones relevantes
        query = self.model.objects.filter(**filtros_and)

        # --- 2. Excluir Conflictos (si hay algo en el carro) ---

        # Si el carro está vacío, no hay nada que excluir.
        # La 'query' de arriba es la respuesta.
        if not estructura_ids_carro:
            return query.select_related(
                'plan_asignatura__asignatura', 'periodo', 'estructura_horario'
            )

        # Si el carro SÍ tiene items, construimos la "Lista Negra"
        # (Usando tu lógica de tabla bidireccional)
        ids_en_conflicto = ConflictoEstructura.objects.filter(
            estructura_a_id__in=estructura_ids_carro
        ).values('estructura_b_id')

        # --- 3. Devolver el resultado final ---
        # Del "universo" de secciones, quitamos la "lista negra"

        return query.exclude(
            estructura_horario_id__in=Subquery(ids_en_conflicto)
        ).select_related(
            # Pre-optimizamos la consulta para que cuando
            # uses estos objetos Seccion, no hagas más consultas
            'plan_asignatura__asignatura',
            'periodo',
            'jornada',
            'estructura_horario'
        )


"""consulta = SeccionRepository().obtener_con_horarios()

count = 0

for item in consulta:
    print(item)
    count += 1
    if count >= 10:
        break

consulta_2 = SeccionRepository().obtener_estructuras_de_secciones('MAIPÚ', 'ANIMACIÓN DIGITAL', 'AAC6421')

for item in consulta_2:
    print(item)
"""

