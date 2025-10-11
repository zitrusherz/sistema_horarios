
from django.db import models
import pickle



class Sede(models.Model):
    nombre = models.CharField(unique=True, max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'sede'

    def __str__(self):
        return self.nombre


class Carrera(models.Model):
    nombre = models.CharField(max_length=100)
    sede = models.ForeignKey(Sede, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'carrera'
        unique_together = [['nombre', 'sede']]

    def __str__(self):
        return f"{self.nombre} - {self.sede.nombre}"


class PlanEstudio(models.Model):
    codigo = models.CharField(max_length=20)
    carrera = models.ForeignKey(Carrera, on_delete=models.PROTECT)
    agno_inicio = models.IntegerField(blank=True, null=True)
    agno_fin = models.IntegerField(blank=True, null=True)
    activo = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'plan_estudio'
        unique_together = [['codigo', 'carrera']]


class Asignatura(models.Model):
    sigla = models.CharField(max_length=20, db_index=True)
    nombre = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'asignatura'

    def __str__(self):
        return f"{self.sigla} - {self.nombre}"


class PlanAsignatura(models.Model):
    plan_estudio = models.ForeignKey(PlanEstudio, on_delete=models.PROTECT)
    asignatura = models.ForeignKey(Asignatura, on_delete=models.PROTECT)
    semestre_sugerido = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'plan_asignatura'
        unique_together = [['plan_estudio', 'asignatura']]


class Seccion(models.Model):
    codigo_seccion = models.CharField(max_length=50, db_index=True)
    plan_asignatura = models.ForeignKey(PlanAsignatura, on_delete=models.PROTECT)
    periodo = models.ForeignKey('PeriodoAcademico', on_delete=models.PROTECT)
    jornada = models.ForeignKey('Jornada', on_delete=models.PROTECT)
    nivel = models.ForeignKey('Nivel', on_delete=models.PROTECT)
    docente = models.CharField(max_length=150, blank=True, null=True)  # Desnormalizado
    asignatura_virtual_sincronica = models.BooleanField(default=False)
    activa = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    horarios = models.ManyToManyField(
        'HorarioSeccion',
        related_name='secciones_horarios',
        blank=True
    )

    def __str__(self):
        """
        Representación en string del objeto Seccion.
        Se activa al hacer print(objeto_seccion).
        """
        # Se asume que los modelos relacionados (periodo, plan_asignatura, etc.)
        # también tienen un método __str__ útil (ej: que devuelva el nombre o código).
        return (
            f"Sección: {self.codigo_seccion} (ID: {self.id})\n"
            f"  ├─ Asignatura: {self.plan_asignatura}\n"
            f"  ├─ Periodo: {self.periodo}\n"
            f"  ├─ Jornada: {self.jornada} | Nivel: {self.nivel}\n"
            f"  ├─ Docente: {self.docente or 'No asignado'}\n"
            f"  └─ Activa: {'Sí' if self.activa else 'No'}"
        )

    class Meta:
        managed = False
        db_table = 'seccion'
        unique_together = [['codigo_seccion', 'periodo', 'plan_asignatura']]
        indexes = [
            models.Index(fields=['periodo', 'activa']),
            models.Index(fields=['plan_asignatura', 'periodo']),
        ]

    @property
    def tiene_horario(self):
        return self.horarioseccion_set.exists()

    def get_estructura_horario(self):
        try:
            return self.seccionestructura_set.first().estructura_horario
        except:
            return None


class HorarioSeccion(models.Model):
    seccion = models.ForeignKey(Seccion, on_delete=models.CASCADE)
    dia_semana = models.ForeignKey('DiaSemana', on_delete=models.PROTECT)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    inicio_minutos_semanales = models.IntegerField(db_index=True)
    fin_minutos_semanales = models.IntegerField(db_index=True)
    duracion_minutos = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'horario_seccion'
        unique_together = [['seccion', 'dia_semana', 'hora_inicio', 'hora_fin']]
        indexes = [
            models.Index(fields=['inicio_minutos_semanales', 'fin_minutos_semanales']),
        ]


class EstructuraHorario(models.Model):
    id_unico = models.CharField(unique=True, max_length=50, db_index=True)
    bitset_comprimido = models.BinaryField(blank=True, null=True)
    primera_aparicion = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    _bitset_cache = None

    @property
    def bitset(self):
        if self._bitset_cache is None and self.bitset_comprimido:
            self._bitset_cache = pickle.loads(self.bitset_comprimido)
        return self._bitset_cache

    def set_bitset(self, bitset_obj):
        self.bitset_comprimido = pickle.dumps(bitset_obj)
        self._bitset_cache = bitset_obj

    class Meta:
        managed = False
        db_table = 'estructura_horario'


class SeccionEstructura(models.Model):
    seccion = models.ForeignKey(Seccion, on_delete=models.CASCADE)
    estructura_horario = models.ForeignKey(EstructuraHorario, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'seccion_estructura'
        unique_together = [['seccion', 'estructura_horario']]



class PeriodoAcademico(models.Model):
    codigo = models.CharField(unique=True, max_length=20)
    fecha_inicio = models.DateField(blank=True, null=True)
    fecha_fin = models.DateField(blank=True, null=True)
    activo = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'periodo_academico'

    def __str__(self):
        return self.codigo


class Jornada(models.Model):
    nombre = models.CharField(unique=True, max_length=20)

    class Meta:
        managed = False
        db_table = 'jornada'

    def __str__(self):
        return self.nombre


class Nivel(models.Model):
    nombre = models.CharField(unique=True, max_length=20)

    class Meta:
        managed = False
        db_table = 'nivel'

    def __str__(self):
        return self.nombre


class DiaSemana(models.Model):
    id = models.IntegerField(primary_key=True)
    nombre = models.CharField(unique=True, max_length=15)
    abreviacion = models.CharField(unique=True, max_length=2)
    orden_semana = models.IntegerField(unique=True)

    class Meta:
        managed = False
        db_table = 'dia_semana'

    def __str__(self):
        return self.nombre


# ============= MODELO ETL (Solo para carga) =============

class StgOferta(models.Model):
    """
    Tabla de staging para ETL
    NO usar en lógica de negocio, solo para carga
    """
    id = models.BigAutoField(primary_key=True)
    fuente_archivo = models.CharField(max_length=255)
    periodo_codigo = models.CharField(max_length=20)
    sede = models.CharField(max_length=100)
    carrera = models.CharField(max_length=150)
    plan = models.CharField(max_length=50)
    jornada = models.CharField(max_length=50)
    nivel = models.CharField(max_length=50)
    sigla = models.CharField(max_length=20)
    asignatura = models.CharField(max_length=255)
    seccion = models.CharField(max_length=50)
    horario_raw = models.CharField(max_length=100)
    docente_raw = models.CharField(max_length=200, blank=True, null=True)
    virtual_sincronica = models.CharField(max_length=50, blank=True, null=True)
    loaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        # cadena corta y clara para logs y prints
        asign = (self.asignatura or "")[:40] + ("…" if self.asignatura and len(self.asignatura) > 40 else "")
        return f"[{self.periodo_codigo}] {self.sigla}-{self.seccion} | {self.sede} | {asign}"

    class Meta:
        managed = False
        db_table = 'stg_oferta'
