
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Value, CharField
from django.db.models.functions import Concat, Lower
from collections import defaultdict
from time import perf_counter
from bitarray import bitarray as bt, frozenbitarray as fb
from ordered_set import OrderedSet

from data.etl.data_transformer import procesar_horarios_staging
from data.etl import horario_a_bitset as hb
from data.models import Seccion, HorarioSeccion, EstructuraHorario


class Command(BaseCommand):
    help = 'Carga horarios y estructuras desde staging'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simula sin guardar cambios'
        )
        parser.add_argument(
            '--batch-size-estructuras',
            type=int,
            default=500,
            help='Tamaño de lote para estructuras'
        )
        parser.add_argument(
            '--batch-size-horarios',
            type=int,
            default=5000,
            help='Tamaño de lote para horarios'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        batch_estructuras = options['batch_size_estructuras']
        batch_horarios = options['batch_size_horarios']

        if dry_run:
            self.stdout.write(self.style.WARNING('\n=== MODO DRY-RUN ===\n'))

        try:
            with transaction.atomic():
                stats = self._ejecutar_flujo(
                    dry_run,
                    batch_estructuras,
                    batch_horarios
                )

                if dry_run:
                    transaction.set_rollback(True)
                    self.stdout.write(self.style.WARNING('\n=== ROLLBACK ==='))
                else:
                    self.stdout.write(self.style.SUCCESS('\n✓ Carga completada'))

                self._mostrar_resumen(stats)

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n✗ Error: {e}'))
            raise

    def _ejecutar_flujo(self, dry_run, batch_estructuras, batch_horarios):
        """Flujo completo de carga."""
        stats = {}
        t_total_inicio = perf_counter()

        # FASE 1: Procesar staging (ETL)
        self.stdout.write('1️⃣  Procesando staging...')
        t0 = perf_counter()
        horarios_combinados = procesar_horarios_staging()
        stats['grupos'] = len(horarios_combinados)
        stats['horarios_totales'] = sum(len(v) for v in horarios_combinados.values())
        stats['t_etl'] = perf_counter() - t0
        self.stdout.write(
            f'   → {stats["grupos"]} grupos, {stats["horarios_totales"]} horarios ({stats["t_etl"]:.2f}s)')

        # FASE 2: Generar bitsets
        self.stdout.write('2️⃣  Generando bitsets...')
        t0 = perf_counter()
        set_bitset, bitset_por_clave = self._generar_bitsets(horarios_combinados)
        stats['bitsets_unicos'] = len(set_bitset)
        stats['t_bitsets'] = perf_counter() - t0
        self.stdout.write(f'   → {stats["bitsets_unicos"]} estructuras únicas ({stats["t_bitsets"]:.2f}s)')

        # FASE 3: Cargar estructuras
        self.stdout.write('3️⃣  Cargando estructuras...')
        t0 = perf_counter()
        hash_a_id, created_count = self._cargar_estructuras(set_bitset, batch_estructuras, dry_run)
        stats['estructuras_nuevas'] = created_count
        stats['estructuras_existentes'] = len(set_bitset) - created_count
        stats['t_estructuras'] = perf_counter() - t0
        self.stdout.write(
            f'   → {created_count} nuevas, {stats["estructuras_existentes"]} existentes ({stats["t_estructuras"]:.2f}s)')

        # FASE 4: Obtener mapping seccion (UNA VEZ)
        self.stdout.write('4️⃣  Resolviendo secciones...')
        t0 = perf_counter()
        seccion_por_clave, dups = self._obtener_mapping_secciones(horarios_combinados)
        stats['t_mapping'] = perf_counter() - t0
        stats['dups_seccion'] = len(dups)
        self.stdout.write(f'   → {len(seccion_por_clave)} secciones mapeadas ({stats["t_mapping"]:.2f}s)')
        if dups:
            self.stdout.write(
                self.style.WARNING(f'   ⚠ {len(dups)} claves con duplicados (usando primer id)')
            )

        # FASE 5: Asociar secciones con estructuras
        self.stdout.write('5️⃣  Asociando secciones → estructuras...')
        t0 = perf_counter()
        stats['secciones_actualizadas'] = self._asociar_secciones_estructuras(
            horarios_combinados,
            bitset_por_clave,
            hash_a_id,
            seccion_por_clave,
            dry_run
        )
        stats['t_asociacion'] = perf_counter() - t0
        self.stdout.write(f'   → {stats["secciones_actualizadas"]} secciones ({stats["t_asociacion"]:.2f}s)')

        # FASE 6: Cargar horarios (UI)
        self.stdout.write('6️⃣  Cargando horarios (UI)...')
        t0 = perf_counter()
        resultado_horarios = self._cargar_horarios_bd(
            horarios_combinados,
            seccion_por_clave,
            batch_horarios,
            dry_run
        )
        stats.update(resultado_horarios)
        stats['t_horarios'] = perf_counter() - t0
        self.stdout.write(f'   → {stats["insertados"]} insertados ({stats["t_horarios"]:.2f}s)')

        stats['t_total'] = perf_counter() - t_total_inicio
        return stats

    @staticmethod
    def _build_key(sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente, periodo_codigo):
        """Construye clave única para Seccion."""
        return "|".join((
            str(sede or ""),
            str(carrera or ""),
            str(plan or ""),
            str(sigla or ""),
            str(jornada or "").lower(),
            str(nivel or "").lower(),
            str(codigo_seccion or ""),
            str(docente or ""),
            str(periodo_codigo or ""),
        ))

    def _obtener_mapping_secciones(self, horarios_combinados):
        """
        Obtiene mapping clave → seccion_id en UNA pasada.

        Returns:
            tuple: (seccion_por_clave, dups_por_clave)
        """
        # Construir claves únicas
        claves_unicas = set()
        for clave in horarios_combinados.keys():
            sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw, virtual_sincronica, periodo_codigo = clave
            claves_unicas.add(
                self._build_key(sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw, periodo_codigo)
            )

        if not claves_unicas:
            return {}, {}

        # Obtener mapping en lotes
        seccion_por_clave = {}
        dups_por_clave = defaultdict(list)
        claves_lista = list(claves_unicas)
        CHUNK = 5000

        base_qs = Seccion.objects.annotate(
            group_key=Concat(
                'plan_asignatura__plan_estudio__carrera__sede__nombre', Value('|'),
                'plan_asignatura__plan_estudio__carrera__nombre', Value('|'),
                'plan_asignatura__plan_estudio__codigo', Value('|'),
                'plan_asignatura__asignatura__sigla', Value('|'),
                Lower('jornada__nombre'), Value('|'),
                Lower('nivel__nombre'), Value('|'),
                'codigo_seccion', Value('|'),
                'docente', Value('|'),
                'periodo__codigo',
                output_field=CharField()
            )
        ).values_list('group_key', 'id')

        for i in range(0, len(claves_lista), CHUNK):
            sub = claves_lista[i:i + CHUNK]
            for gk, sid in base_qs.filter(group_key__in=sub):
                if gk in seccion_por_clave:
                    dups_por_clave[gk].append(sid)
                    continue
                seccion_por_clave[gk] = sid

        return seccion_por_clave, dups_por_clave

    def _generar_bitsets(self, horarios_combinados):
        """Genera bitsets únicos y mapping clave → bitset."""
        set_bitset = OrderedSet()
        bitset_por_clave = {}

        for clave, lista_horarios in horarios_combinados.items():
            bitset_semanal = bt(hb.MINUTOS_SEMANAL_BITSET)

            for h in lista_horarios:
                if h.get('dia') == 'sin dia':
                    continue

                try:
                    bloque = hb.crear_bitset_semanal(
                        h["inicio_minutos_semanales"],
                        h["fin_minutos_semanales"]
                    )
                    bitset_semanal |= bloque
                except ValueError as e:
                    self.stdout.write(
                        self.style.WARNING(f'   ⚠ Horario ignorado: {e}')
                    )
                    continue

            if bitset_semanal.any():
                frozen = fb(bitset_semanal)
                set_bitset.add(frozen)
                bitset_por_clave[clave] = frozen

        return set_bitset, bitset_por_clave

    def _cargar_estructuras(self, bitsets_unicos, batch_size, dry_run):
        """
        Carga estructuras y retorna (mapping hash → id, cantidad creadas).

        Returns:
            tuple: (hash_a_id, created_count)
        """
        # Obtener existentes en UNA query
        existing = dict(
            EstructuraHorario.objects.values_list('id_unico', 'id')
        )

        hash_a_id = {}
        estructuras = []
        created_count = 0

        for frozen_bitset in bitsets_unicos:
            hash_val = hb.calcular_hash(frozen_bitset)

            # Ya existe? Usar el id
            if hash_val in existing:
                hash_a_id[hash_val] = existing[hash_val]
                continue

            # Nueva estructura
            estructuras.append(
                EstructuraHorario(
                    id_unico=hash_val,
                    bitset_comprimido=frozen_bitset.tobytes()
                )
            )

            if len(estructuras) >= batch_size:
                if not dry_run:
                    creadas = EstructuraHorario.objects.bulk_create(
                        estructuras,
                        ignore_conflicts=True
                    )
                    created_count += len(creadas)
                    for est in creadas:
                        hash_a_id[est.id_unico] = est.id
                else:
                    # En dry_run contamos lo que se CREARÍA
                    created_count += len(estructuras)
                estructuras = []

        # Lote final
        if estructuras:
            if not dry_run:
                creadas = EstructuraHorario.objects.bulk_create(
                    estructuras,
                    ignore_conflicts=True
                )
                created_count += len(creadas)
                for est in creadas:
                    hash_a_id[est.id_unico] = est.id
            else:
                created_count += len(estructuras)

        return hash_a_id, created_count

    def _asociar_secciones_estructuras(self, horarios_combinados, bitset_por_clave,
                                       hash_a_id, seccion_por_clave, dry_run):
        """
        Actualiza Seccion.estructura_horario_id.
        Recibe seccion_por_clave ya calculado.
        """
        secciones_a_actualizar = []

        for clave in horarios_combinados.keys():
            sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw, virtual_sincronica, periodo_codigo = clave
            gk = self._build_key(sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw,
                                 periodo_codigo)

            seccion_id = seccion_por_clave.get(gk)
            if not seccion_id:
                continue

            frozen_bitset = bitset_por_clave.get(clave)
            if not frozen_bitset:
                continue

            hash_val = hb.calcular_hash(frozen_bitset)
            estructura_id = hash_a_id.get(hash_val)

            if estructura_id:
                secciones_a_actualizar.append(
                    Seccion(id=seccion_id, estructura_horario_id=estructura_id)
                )

        # Bulk update
        if secciones_a_actualizar and not dry_run:
            Seccion.objects.bulk_update(
                secciones_a_actualizar,
                ['estructura_horario_id'],
                batch_size=500
            )

        return len(secciones_a_actualizar)

    def _cargar_horarios_bd(self, horarios_combinados, seccion_por_clave, batch_size, dry_run):
        """
        Carga horarios a horario_seccion.
        Recibe seccion_por_clave ya calculado.
        """
        stats = {
            'procesados': 0,
            'insertados': 0,
            'secciones_no_encontradas': 0,
            'errores': []
        }

        t0 = perf_counter()

        # Construir objetos
        to_insert = []

        for clave, lista_horarios in horarios_combinados.items():
            stats['procesados'] += 1
            sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw, virtual_sincronica, periodo_codigo = clave
            gk = self._build_key(sede, carrera, plan, sigla, jornada, nivel, codigo_seccion, docente_raw,
                                 periodo_codigo)

            seccion_id = seccion_por_clave.get(gk)
            if not seccion_id:
                stats['secciones_no_encontradas'] += 1
                stats['errores'].append({
                    'tipo': 'NO_ENCONTRADA',
                    'codigo_seccion': codigo_seccion,
                    'periodo': periodo_codigo,
                })
                continue

            for h in lista_horarios:
                to_insert.append(HorarioSeccion(
                    seccion_id=seccion_id,
                    dia_semana_id=h['dia_id'],
                    hora_inicio=h['hora_inicio'],
                    hora_fin=h['hora_fin'],
                    inicio_minutos_semanales=h['inicio_minutos_semanales'],
                    fin_minutos_semanales=h['fin_minutos_semanales'],
                    duracion_minutos=h['duracion_minutos'],
                    docente=docente_raw
                ))
                stats['insertados'] += 1

        t1 = perf_counter()

        # Insertar
        if not dry_run and to_insert:
            HorarioSeccion.objects.bulk_create(
                to_insert,
                ignore_conflicts=True,
                batch_size=batch_size
            )

        t2 = perf_counter()

        # Output
        self.stdout.write('\n' + '=' * 74)
        self.stdout.write(f"CARGA DE HORARIOS - {'DRY RUN' if dry_run else 'PRODUCCIÓN'}")
        self.stdout.write('=' * 74)
        self.stdout.write(f"Construcción: {t1 - t0:.2f}s  |  Inserción: {t2 - t1:.2f}s  |  Total: {t2 - t0:.2f}s")
        self.stdout.write(f"Grupos procesados: {stats['procesados']}")
        self.stdout.write(f"Horarios insertados: {stats['insertados']}  |  BATCH_SIZE={batch_size}")

        if stats['secciones_no_encontradas']:
            self.stdout.write(
                self.style.WARNING(f"Secciones no encontradas: {stats['secciones_no_encontradas']}")
            )

        if stats['errores']:
            self.stdout.write('\n' + '=' * 74)
            self.stdout.write(self.style.ERROR(f"ERRORES ({len(stats['errores'])})"))
            self.stdout.write('=' * 74)
            for e in stats['errores'][:10]:
                self.stdout.write(f"  • {e}")
            if len(stats['errores']) > 10:
                self.stdout.write(f"  ... y {len(stats['errores']) - 10} más")

        self.stdout.write('=' * 74 + '\n')

        return stats

    def _mostrar_resumen(self, stats):
        """Muestra resumen final."""
        self.stdout.write('\n' + '=' * 70)
        self.stdout.write(self.style.SUCCESS('RESUMEN DE CARGA'))
        self.stdout.write('=' * 70)
        self.stdout.write(f"Grupos procesados:         {stats['grupos']:>8}")
        self.stdout.write(f"Horarios totales:          {stats['horarios_totales']:>8}")
        self.stdout.write(f"Bitsets únicos:            {stats['bitsets_unicos']:>8}")
        self.stdout.write(f"Estructuras nuevas:        {stats['estructuras_nuevas']:>8}")
        self.stdout.write(f"Estructuras existentes:    {stats['estructuras_existentes']:>8}")
        self.stdout.write(f"Secciones actualizadas:    {stats['secciones_actualizadas']:>8}")
        self.stdout.write(f"Horarios insertados:       {stats['insertados']:>8}")

        if stats.get('dups_seccion', 0) > 0:
            self.stdout.write(self.style.WARNING(
                f"Secciones duplicadas:      {stats['dups_seccion']:>8}"
            ))

        if stats.get('secciones_no_encontradas', 0) > 0:
            self.stdout.write(self.style.WARNING(
                f"Secciones no encontradas:  {stats['secciones_no_encontradas']:>8}"
            ))

        self.stdout.write('=' * 70)
        self.stdout.write(f"TIEMPO TOTAL: {stats['t_total']:.2f}s")
        self.stdout.write('=' * 70)