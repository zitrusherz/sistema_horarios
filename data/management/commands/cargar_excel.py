# data/management/commands/cargar_excel.py

import sys
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
import pandas as pd

from data.etl.file_discovery import ExcelFileDiscovery
from data.etl.excel_reader import ExcelReader
from data.repositories.staging_repository import StagingRepository


class Command(BaseCommand):
    help = 'Carga archivos Excel a tabla staging (stg_oferta)'

    def add_arguments(self, parser):
        parser.add_argument(
            'directorio',
            nargs='?',
            type=str,
            help='Directorio con archivos Excel. Si no se especifica, usa STATIC_ROOT o STATICFILES_DIRS'
        )
        parser.add_argument(
            '--periodo',
            type=str,
            required=True,
            help='Código del periodo académico (ej: 2025-2)'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Tamaño de lote para inserción (default: 1000)'
        )

    def handle(self, *args, **options):
        directorio = options.get('directorio')
        periodo = options['periodo']
        batch_size = options['batch_size']

        # Validar batch_size
        if not (1 <= batch_size <= 10000):
            raise CommandError('batch-size debe estar entre 1 y 10000')

        # Determinar directorio a procesar
        if directorio:
            dir_path = Path(directorio)
            if not dir_path.exists():
                raise CommandError(f'Directorio no existe: {directorio}')
            if not dir_path.is_dir():
                raise CommandError(f'La ruta no es un directorio: {directorio}')
        else:
            dir_path = self._get_static_dir()

        self.stdout.write(f'\n📂 Buscando archivos Excel en: {dir_path}')

        try:
            # 1. Descubrir archivos
            archivos = ExcelFileDiscovery(str(dir_path)).discover_files()

            if not archivos:
                self.stdout.write(self.style.WARNING('❌ No se encontraron archivos Excel'))
                return

            self.stdout.write(f'✓ Encontrados {len(archivos)} archivo(s)\n')

            # 2. Leer y consolidar
            dataframes = []
            archivos_exitosos = []
            archivos_fallidos = []

            for nombre, ruta in archivos.items():
                try:
                    self.stdout.write(f'📖 Leyendo: {nombre}')
                    data = ExcelReader().read_and_normalize(ruta, periodo)

                    if data and data.dataframe is not None and not data.dataframe.empty:
                        dataframes.append(data.dataframe)
                        archivos_exitosos.append(nombre)
                        self.stdout.write(
                            self.style.SUCCESS(f'   ✓ {len(data.dataframe)} filas leídas')
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'   ⚠ Archivo vacío o sin datos válidos')
                        )

                except Exception as e:
                    archivos_fallidos.append((nombre, str(e)))
                    self.stdout.write(
                        self.style.ERROR(f'   ✗ Error: {str(e)}')
                    )
                    continue

            # 3. Verificar si hay datos para procesar
            if not dataframes:
                self.stdout.write(
                    self.style.ERROR('\n❌ No se pudo leer ningún archivo correctamente')
                )
                return

            # 4. Consolidar DataFrames
            self.stdout.write('\n🔄 Consolidando datos...')
            df_completo = pd.concat(dataframes, ignore_index=True)
            registros = df_completo.to_dict('records')

            self.stdout.write(f'✓ Total registros a procesar: {len(registros)}')

            # 5. Insertar con deduplicación
            self.stdout.write('\n💾 Insertando en base de datos...')
            repo = StagingRepository()

            insertados, duplicados = repo.bulk_insert_deduplicado(
                registros,
                batch_size=batch_size
            )

            # 6. Mostrar resumen
            self._mostrar_resumen(
                archivos_exitosos=archivos_exitosos,
                archivos_fallidos=archivos_fallidos,
                total_registros=len(registros),
                insertados=insertados,
                duplicados=duplicados,
                periodo=periodo
            )

        except Exception as e:
            raise CommandError(f'Error en carga: {str(e)}')

    def _get_static_dir(self) -> Path:
        """Determina el directorio static a usar"""
        # Prioridad 1: STATIC_ROOT (producción)
        if getattr(settings, "STATIC_ROOT", None):
            return Path(settings.STATIC_ROOT)

        # Prioridad 2: Primera entrada en STATICFILES_DIRS
        staticfiles_dirs = getattr(settings, "STATICFILES_DIRS", [])
        if staticfiles_dirs:
            return Path(staticfiles_dirs[0])

        # Fallback: carpeta 'static' en raíz del proyecto
        base_dir = Path(settings.BASE_DIR)
        static_dir = base_dir / "static"

        if not static_dir.exists():
            raise CommandError(
                'No se pudo determinar directorio static. '
                'Define STATIC_ROOT o STATICFILES_DIRS en settings.py'
            )

        return static_dir

    def _mostrar_resumen(self, archivos_exitosos, archivos_fallidos,
                         total_registros, insertados, duplicados, periodo):
        """Muestra resumen final de la carga"""
        self.stdout.write('\n' + '=' * 70)
        self.stdout.write(self.style.SUCCESS('RESUMEN DE CARGA'))
        self.stdout.write('=' * 70)

        # Archivos procesados
        self.stdout.write(f'\n📁 Archivos procesados:')
        for nombre in archivos_exitosos:
            self.stdout.write(f'   ✓ {nombre}')

        # Archivos fallidos
        if archivos_fallidos:
            self.stdout.write(f'\n❌ Archivos con errores:')
            for nombre, error in archivos_fallidos:
                self.stdout.write(self.style.ERROR(f'   ✗ {nombre}'))
                self.stdout.write(f'     Razón: {error}')

        # Estadísticas
        self.stdout.write(f'\n📊 Estadísticas:')
        self.stdout.write(f'   Periodo:              {periodo}')
        self.stdout.write(f'   Archivos exitosos:    {len(archivos_exitosos)}')
        self.stdout.write(f'   Archivos fallidos:    {len(archivos_fallidos)}')
        self.stdout.write(f'   Total registros:      {total_registros}')
        self.stdout.write(self.style.SUCCESS(f'   ✓ Insertados:         {insertados}'))
        self.stdout.write(self.style.WARNING(f'   ⊘ Duplicados:         {duplicados}'))

        self.stdout.write('=' * 70)

        if insertados > 0:
            self.stdout.write(
                self.style.SUCCESS(f'\n✓ Carga completada exitosamente')
            )
        elif duplicados > 0:
            self.stdout.write(
                self.style.WARNING(
                    '\n⚠ Todos los registros ya existían (duplicados)'
                )
            )
        else:
            self.stdout.write(
                self.style.ERROR('\n✗ No se insertó ningún registro')
            )