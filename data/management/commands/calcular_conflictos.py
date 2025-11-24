
from django.core.management.base import BaseCommand
from data.etl.conflict_calculator import ConflictCalculator
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Calcula conflictos entre estructuras de horarios'

    def add_arguments(self, parser):
        parser.add_argument(
            '--forzar-recalculo',
            action='store_true',
            help='ELIMINA todos los conflictos y recalcula desde cero (usar solo si hay errores)'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=10000,
            help='Tamaño de lote para inserciones (default: 10000)'
        )

    def handle(self, *args, **options):
        calculator = ConflictCalculator()
        calculator.BATCH_SIZE = options['batch_size']

        # Por defecto NO limpia (comportamiento normal)
        limpiar = options['forzar_recalculo']

        if limpiar:
            self.stdout.write(self.style.WARNING(
                '⚠️  ADVERTENCIA: Esto eliminará TODOS los conflictos existentes'
            ))
            respuesta = input('¿Estás seguro? Escribe "CONFIRMAR" para continuar: ')
            if respuesta != 'CONFIRMAR':
                self.stdout.write(self.style.ERROR('Operación cancelada'))
                return
        else:
            self.stdout.write(self.style.SUCCESS(
                'Modo incremental: Se agregarán conflictos de estructuras nuevas'
            ))

        try:
            dict_conflictos = calculator.calcular_todos(
                limpiar_existentes=limpiar,
                insertar_bd=True
            )

            stats = calculator.obtener_estadisticas()

            self.stdout.write(self.style.SUCCESS(
                f"\n✓ Cálculo completado exitosamente\n"
                f"  Motor: {stats['engine']}\n"
                f"  Estructuras: {stats['estructuras']:,}\n"
                f"  Conflictos detectados: {stats['conflictos_detectados']:,}\n"
                f"  Conflictos insertados: {stats['conflictos_insertados']:,}\n"
                f"  Tiempo total: {stats['tiempo_total']:.2f}s\n"
            ))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))
            logger.exception('Error en cálculo de conflictos')
            raise