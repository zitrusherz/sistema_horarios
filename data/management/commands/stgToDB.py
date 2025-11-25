# data/management/commands/normalizar_staging.py

from django.core.management.base import BaseCommand
from django.db import transaction, connection
from data.models import StgOferta, Sede, Nivel, Jornada


class Command(BaseCommand):
    help = 'Normaliza datos de stg_oferta a tablas definitivas'

    def add_arguments(self, parser):
        parser.add_argument(
            '--periodo',
            type=str,
            help='Código del periodo a procesar (ej: 2025-2). Si no se especifica, procesa todos.'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simula la ejecución sin hacer cambios reales (rollback al final)'
        )

    def handle(self, *args, **options):
        periodo = options.get('periodo')
        dry_run = options.get('dry_run', False)

        if dry_run:
            self.stdout.write(self.style.WARNING('=== MODO DRY-RUN: No se guardarán cambios ==='))

        try:
            with transaction.atomic():
                stats = self._normalizar(periodo)

                if dry_run:
                    self.stdout.write(self.style.WARNING('\n=== ROLLBACK: Cambios revertidos ==='))
                    transaction.set_rollback(True)
                else:
                    self.stdout.write(self.style.SUCCESS('\n✓ Normalización completada exitosamente'))

                self._mostrar_estadisticas(stats)

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n✗ Error en normalización: {str(e)}'))
            raise

    def _normalizar(self, periodo=None):
        """Ejecuta el proceso de normalización completo"""
        stats = {}

        # Construir WHERE clause para SQL raw
        periodo_filter = f"AND stg.periodo_codigo = '{periodo}'" if periodo else ""

        self.stdout.write('\n1️⃣  Procesando periodos académicos...')
        stats['periodos'] = self._normalizar_periodos(periodo_filter)

        self.stdout.write('2️⃣  Procesando sedes...')
        stats['sedes'] = self._normalizar_sedes(periodo)

        self.stdout.write('3️⃣  Procesando carreras...')
        stats['carreras'] = self._normalizar_carreras(periodo_filter)

        self.stdout.write('4️⃣  Procesando planes de estudio...')
        stats['planes'] = self._normalizar_planes(periodo_filter)

        self.stdout.write('5️⃣  Procesando asignaturas...')
        stats['asignaturas'] = self._normalizar_asignaturas(periodo_filter)

        self.stdout.write('6️⃣  Procesando relaciones plan-asignatura...')
        stats['plan_asignaturas'] = self._normalizar_plan_asignaturas(periodo_filter)

        self.stdout.write('7️⃣  Procesando niveles...')
        stats['niveles'] = self._normalizar_niveles(periodo)

        self.stdout.write('8️⃣  Procesando jornadas...')
        stats['jornadas'] = self._normalizar_jornadas(periodo)

        self.stdout.write('9️⃣  Procesando secciones...')
        stats['secciones'] = self._normalizar_secciones(periodo_filter)

        return stats

    def _normalizar_periodos(self, periodo_filter):
        """INSERT INTO periodo_academico"""
        with connection.cursor() as cursor:
            cursor.execute("RoLLBACK")  # Asegura que no haya transacción abierta
            periodos = cursor.execute(f"SELECT periodo FROM periodo WHERE periodo = '{periodo_filter}'")
            if periodos:
                return 0

            cursor.execute(f"""
                INSERT INTO periodo_academico (codigo, activo)
                SELECT DISTINCT periodo_codigo, 1
                FROM stg_oferta stg
                WHERE periodo_codigo NOT IN (
                    SELECT codigo FROM periodo_academico
                )
                {periodo_filter}
            """)
            return cursor.rowcount

    def _normalizar_sedes(self, periodo):
        """INSERT INTO sede usando ORM"""
        filtro = {'periodo_codigo': periodo} if periodo else {}
        query = StgOferta.objects.filter(**filtro).values_list('sede', flat=True).distinct()
        sedes_existentes = set(Sede.objects.values_list('nombre', flat=True))

        nuevas_sedes = [
            Sede(nombre=sede)
            for sede in query
            if sede and sede not in sedes_existentes
        ]

        if nuevas_sedes:
            Sede.objects.bulk_create(nuevas_sedes, ignore_conflicts=True)

        return len(nuevas_sedes)

    def _normalizar_carreras(self, periodo_filter):
        """INSERT INTO carrera"""
        with connection.cursor() as cursor:
            cursor.execute(f"""
                INSERT INTO carrera (nombre, sede_id)
                SELECT DISTINCT stg.carrera, s.id 
                FROM stg_oferta stg
                JOIN sede s ON s.nombre = stg.sede
                LEFT JOIN carrera c 
                  ON c.nombre = stg.carrera AND c.sede_id = s.id
                WHERE stg.sede <> '' 
                  AND stg.carrera <> ''
                  AND c.id IS NULL
                  {periodo_filter}
            """)
            return cursor.rowcount

    def _normalizar_planes(self, periodo_filter):
        """INSERT INTO plan_estudio"""
        with connection.cursor() as cursor:
            cursor.execute(f"""
                INSERT INTO plan_estudio (codigo, carrera_id, activo)
                SELECT DISTINCT stg.plan, c.id, 1
                FROM stg_oferta stg
                JOIN sede s ON s.nombre = stg.sede
                JOIN carrera c ON c.nombre = stg.carrera AND c.sede_id = s.id
                LEFT JOIN plan_estudio pe 
                  ON pe.codigo = stg.plan AND pe.carrera_id = c.id
                WHERE stg.carrera <> ''
                  AND stg.plan <> ''
                  AND pe.id IS NULL
                  {periodo_filter}
            """)
            return cursor.rowcount

    def _normalizar_asignaturas(self, periodo_filter):
        """INSERT INTO asignatura"""
        with connection.cursor() as cursor:
            cursor.execute(f"""
                INSERT INTO asignatura (sigla, nombre)
                SELECT DISTINCT stg.sigla, stg.asignatura
                FROM stg_oferta stg
                LEFT JOIN asignatura a ON a.sigla = stg.sigla
                WHERE stg.sigla <> ''
                  AND stg.asignatura <> ''
                  AND a.id IS NULL
                  {periodo_filter}
            """)
            return cursor.rowcount

    def _normalizar_plan_asignaturas(self, periodo_filter):
        """INSERT INTO plan_asignatura"""
        with connection.cursor() as cursor:
            cursor.execute(f"""
                INSERT INTO plan_asignatura (plan_estudio_id, asignatura_id, sigla_plan)
                SELECT DISTINCT pe.id, a.id, a.sigla
                FROM stg_oferta stg
                JOIN sede se ON se.nombre = stg.sede
                JOIN carrera c ON c.nombre = stg.carrera AND c.sede_id = se.id
                JOIN plan_estudio pe ON pe.codigo = stg.plan AND pe.carrera_id = c.id
                JOIN asignatura a ON a.sigla = stg.sigla
                LEFT JOIN plan_asignatura pa 
                  ON pa.plan_estudio_id = pe.id AND pa.asignatura_id = a.id
                WHERE pa.id IS NULL
                  AND stg.sigla <> '' 
                  AND stg.plan <> ''
                  {periodo_filter}
            """)
            return cursor.rowcount

    def _normalizar_niveles(self, periodo):
        """INSERT INTO nivel usando ORM"""
        filtro = {'periodo_codigo': periodo} if periodo else {}
        query = StgOferta.objects.filter(**filtro).values_list('nivel', flat=True).distinct()
        niveles_existentes = set(Nivel.objects.values_list('nombre', flat=True))

        nuevos_niveles = [
            Nivel(nombre=nivel)
            for nivel in query
            if nivel and nivel not in niveles_existentes
        ]

        if nuevos_niveles:
            Nivel.objects.bulk_create(nuevos_niveles, ignore_conflicts=True)

        return len(nuevos_niveles)

    def _normalizar_jornadas(self, periodo):
        """INSERT INTO jornada usando ORM"""
        filtro = {'periodo_codigo': periodo} if periodo else {}
        query = StgOferta.objects.filter(**filtro).values_list('jornada', flat=True).distinct()
        jornadas_existentes = set(Jornada.objects.values_list('nombre', flat=True))

        nuevas_jornadas = [
            Jornada(nombre=jornada)
            for jornada in query
            if jornada and jornada not in jornadas_existentes
        ]

        if nuevas_jornadas:
            Jornada.objects.bulk_create(nuevas_jornadas, ignore_conflicts=True)

        return len(nuevas_jornadas)

    def _normalizar_secciones(self, periodo_filter):
        """INSERT INTO seccion - Con manejo de duplicados"""
        with connection.cursor() as cursor:
            # Primero, verificar qué constraint UNIQUE existe realmente
            cursor.execute("""
                INSERT IGNORE INTO seccion (
                    codigo_seccion, plan_asignatura_id, periodo_id, 
                    jornada_id, nivel_id, docente, asignatura_virtual_sincronica, activa
                )
                SELECT DISTINCT
                    stg.seccion,
                    pa.id,
                    per.id,
                    jor.id,
                    nivel.id,
                    stg.docente_raw,
                    CASE 
                        WHEN stg.virtual_sincronica IS NOT NULL AND stg.virtual_sincronica <> ''
                        THEN 1 ELSE 0 
                    END,
                    1
                FROM stg_oferta stg
                JOIN sede ON sede.nombre = stg.sede
                JOIN carrera ca ON ca.nombre = stg.carrera AND ca.sede_id = sede.id
                JOIN plan_estudio pe ON pe.codigo = stg.plan AND pe.carrera_id = ca.id
                JOIN asignatura asig ON asig.sigla = stg.sigla
                JOIN plan_asignatura pa ON pa.plan_estudio_id = pe.id AND pa.asignatura_id = asig.id
                JOIN jornada jor ON jor.nombre = stg.jornada
                JOIN nivel ON nivel.nombre = stg.nivel
                JOIN periodo_academico per ON per.codigo = stg.periodo_codigo
                WHERE 1=1
                  {periodo_filter}
            """.format(periodo_filter=periodo_filter))

            return cursor.rowcount

    def _mostrar_estadisticas(self, stats):
        """Muestra resumen de la normalización"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(self.style.SUCCESS('RESUMEN DE NORMALIZACIÓN'))
        self.stdout.write('=' * 60)

        for tabla, count in stats.items():
            emoji = '✓' if count > 0 else '○'
            self.stdout.write(f'{emoji} {tabla.ljust(20)}: {count:>6} registros nuevos')

        total = sum(stats.values())
        self.stdout.write('=' * 60)
        self.stdout.write(f'TOTAL:                  {total:>6} registros insertados')
        self.stdout.write('=' * 60)