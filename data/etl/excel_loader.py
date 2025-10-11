import os
import sys
from pathlib import Path
from file_discovery import ExcelFileDiscovery
from excel_reader import ExcelReader
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sistema_horarios.settings")

import django

django.setup()

from django.conf import settings
from data.models import StgOferta
from data.repositories.staging_repository import StagingRepository

import pandas as pd


def get_static_dir():
    if getattr(settings, "STATIC_ROOT", None):
        return str(settings.STATIC_ROOT)

    for p in getattr(settings, "STATICFILES_DIRS", []):
        return str(p)

    return str(BASE_DIR / "static")


STATIC_DIR = get_static_dir()
archivos = ExcelFileDiscovery(STATIC_DIR).discover_files()

# Consolidar todos los DataFrames primero
dataframes = []
for nombre, ruta in archivos.items():
    data = ExcelReader().read_and_normalize(ruta, "2025-2")
    if data:
        dataframes.append(data.dataframe)

if not dataframes:
    print("No hay datos para insertar")
    sys.exit(0)

# Concatenar todos los DataFrames en uno solo
df_completo = pd.concat(dataframes, ignore_index=True)
registros = df_completo.to_dict('records')

# USA EL REPOSITORY
repo = StagingRepository()
insertados, duplicados = repo.bulk_insert_deduplicado(
    registros,
    batch_size=1000
)

print(f"✓ Insertados: {insertados}")
print(f"⊘ Duplicados omitidos: {duplicados}")