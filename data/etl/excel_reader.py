import pandas as pd
from dataclasses import dataclass
from pathlib import Path

@dataclass
class ExcelData:
    """Encapsula datos leídos de Excel con metadata"""
    dataframe: pd.DataFrame
    archivo: str
    filas_originales: int
    filas_procesadas: int


class ExcelReader:



    COLUMNS_MAP = {
        "Sede": "sede",
        "Carrera": "carrera",
        "Plan": "plan",
        "Jornada": "jornada",
        "Nivel": "nivel",
        "Sigla": "sigla",
        "Asignatura": "asignatura",
        "Sección": "seccion",
        "Horario": "horario_raw",
        "Docente": "docente_raw",
        "ASIGNATURA VIRTUAL SINCRONICA": "virtual_sincronica",
    }

    def read_and_normalize(self, archivo_path: str, periodo: str) -> ExcelData:
        """Lee Excel y lo normaliza según el formato esperado"""
        try:
            df = pd.read_excel(archivo_path, sheet_name=0, dtype=str)
            filas_originales = len(df)

            # Validar columnas requeridas
            columnas_faltantes = set(self.COLUMNS_MAP.keys()) - set(df.columns)
            if columnas_faltantes:
                raise ValueError(f"Columnas faltantes en {archivo_path}: {columnas_faltantes}")

            # Normalizar
            df = df.rename(columns=self.COLUMNS_MAP)
            df = df.fillna("")

            # Limpiar strings
            for col in self.COLUMNS_MAP.values():
                if col in df.columns:
                    df[col] = df[col].astype(str).str.strip().str.upper()

            # Agregar metadata
            df["periodo_codigo"] = periodo
            df["fuente_archivo"] = Path(archivo_path).name.lower()

            # Eliminar duplicados
            df = df.drop_duplicates()

            return ExcelData(
                dataframe=df,
                archivo=archivo_path,
                filas_originales=filas_originales,
                filas_procesadas=len(df)
            )

        except Exception as e:
            raise Exception(f"Error procesando {archivo_path}: {str(e)}")
