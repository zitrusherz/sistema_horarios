from typing import Dict
from pathlib import Path


class ExcelFileDiscovery:

    VALID_EXTENSIONS = ('.xlsx', '.xls')
    IGNORE_PREFIXES = ('~$',)

    def __init__(self, carpeta: str):
        self.carpeta = Path(carpeta)
        if not self.carpeta.exists():
            raise FileNotFoundError(f"Carpeta no encontrada: {carpeta}")

    def discover_files(self) -> Dict[str, str]:
        """Retorna dict con nombre_archivo -> ruta_completa"""
        archivos = {}

        for archivo in self.carpeta.iterdir():
            if not archivo.is_file():
                continue

            nombre_lower = archivo.name.lower()

            # Validar extensión
            if not nombre_lower.endswith(self.VALID_EXTENSIONS):
                continue

            # Ignorar archivos temporales
            if any(nombre_lower.startswith(prefix) for prefix in self.IGNORE_PREFIXES):
                continue

            archivos[nombre_lower] = str(archivo)

        return archivos