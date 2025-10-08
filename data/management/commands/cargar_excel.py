from django.core.management.base import BaseCommand, CommandError
import os
import pandas as pd



class Command(BaseCommand):
    help = 'Carga datos desde un archivo Excel'

    def add_arguments(self, parser):
        parser.add_argument('file_path', type=str, help='Ruta al archivo Excel')

    def handle(self, *args, **kwargs):
        file_path = kwargs['file_path']
        try:
            # Aquí iría la lógica para cargar y procesar el archivo Excel
            archivos = ExcelLoader(file_path).load_all_files(os.path.dirname(file_path))
            for nombre_excel, ruta in archivos.items():
                self.stdout.write(f'Procesando: {nombre_excel}')
                df = pd.read_excel(ruta, sheet_name=0, dtype=str).fillna("")
                df_procesado = DataProcessor(df).procesar(nombre_excel)

                # Aquí se podría insertar df_procesado en la base de datos


                self.stdout.write(f'Archivo {nombre_excel} procesado con {len(df_procesado)} filas.')

            self.stdout.write(self.style.SUCCESS(f'Archivo {file_path} cargado exitosamente.'))
        except Exception as e:
            raise CommandError(f'Error al cargar el archivo: {e}')


class ExcelLoader:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.dataframe = None

    def load(self) -> pd.DataFrame:
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"El archivo {self.file_path} no existe.")

        try:
            self.dataframe = pd.read_excel(self.file_path)
            return self.dataframe
        except Exception as e:
            raise ValueError(f"Error al leer el archivo Excel: {e}")


    def load_all_files(self, directory: str) -> dict:
        archivos = {}
        for f in os.listdir(directory):
            excel_valido = f.lower().endswith((".xlsx", ".xls")) and not f.startswith("~$")
            nombre = os.path.basename(f).lower()
            if excel_valido and nombre not in archivos:
                archivos[nombre] = os.path.join(directory, f)
            else:
                raise ValueError("No se encontraron archivos Excel en el directorio especificado.")
        return archivos

class DataProcessor:
    def __init__(self, dataframe: pd.DataFrame):
        self.dataframe = dataframe

    def procesar(self, fuente_archivo) -> pd.DataFrame:
        df = self.dataframe.rename(columns={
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
            "ASIGNATURA VIRTUAL SINCRONICA": "virtual_sincronica"
        })

        df["periodo_codigo"] = "2025-2"
        df["fuente_archivo"] = fuente_archivo.lower()

        for c in df.columns[:-2]:
            df[c] = df[c].str.strip().str.upper()
        df = df.drop_duplicates()
        return df