from __future__ import annotations
import os
from dataclasses import dataclass, field
from typing import Dict, List
import pandas as pd
from django.db import transaction
from data.models import StgOferta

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
TARGET_COLS = set(COLUMNS_MAP.values())
DEDUP_KEY = [
    "periodo_codigo","plan","seccion","horario_raw","docente_raw","carrera","sede","fuente_archivo"
]
CHUNK_SIZE = 5000

@dataclass
class FileReport:
    archivo: str
    insertadas: int = 0
    ignoradas_por_duplicado: int = 0
    errores: List[str] = field(default_factory=list)

@dataclass
class LoadReport:
    por_archivo: Dict[str, FileReport] = field(default_factory=dict)
    @property
    def total_insertadas(self) -> int:
        return sum(r.insertadas for r in self.por_archivo.values())

def _discover_excels(carpeta: str) -> Dict[str,str]:
    return {
        f.lower(): os.path.join(carpeta, f)
        for f in os.listdir(carpeta)
        if f.lower().endswith((".xlsx",".xls")) and not f.startswith("~$")
    }

def _normalize(df: pd.DataFrame, archivo: str, periodo: str) -> pd.DataFrame:
    df = df.rename(columns=COLUMNS_MAP)
    faltantes = TARGET_COLS - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas: {sorted(faltantes)}")

    df = df.fillna("")
    for c in TARGET_COLS:
        df[c] = df[c].astype(str).str.strip().str.upper()

    df["periodo_codigo"] = periodo
    df["fuente_archivo"] = os.path.basename(archivo).lower()
    df = df.drop_duplicates()
    return df

def _to_objects(df: pd.DataFrame) -> List[StgOferta]:
    return [
        StgOferta(
            fuente_archivo=row["fuente_archivo"],
            periodo_codigo=row["periodo_codigo"],
            sede=row["sede"],
            carrera=row["carrera"],
            plan=row["plan"],
            jornada=row["jornada"],
            nivel=row["nivel"],
            sigla=row["sigla"],
            asignatura=row["asignatura"],
            seccion=row["seccion"],
            horario_raw=row["horario_raw"],
            docente_raw=row["docente_raw"],
            virtual_sincronica=row.get("virtual_sincronica",""),
        )
        for _, row in df.iterrows()
    ]

def load_folder(carpeta: str, periodo: str) -> LoadReport:
    report = LoadReport()
    archivos = _discover_excels(carpeta)
    for nombre, ruta in archivos.items():
        fr = report.por_archivo[nombre] = FileReport(archivo=nombre)
        try:
            df = pd.read_excel(ruta, sheet_name=0, dtype=str)
            df = _normalize(df, archivo=nombre, periodo=periodo)
            if df.empty:
                continue

            # Idempotencia respaldada por índice único en BD sobre DEDUP_KEY
            objs = _to_objects(df)
            with transaction.atomic():
                StgOferta.objects.bulk_create(
                    objs, batch_size=CHUNK_SIZE, ignore_conflicts=True
                )
                fr.insertadas += len(objs)

        except Exception as e:
            fr.errores.append(str(e))
    return report
