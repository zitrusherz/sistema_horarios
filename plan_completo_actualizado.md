# Plan Completo Actualizado: Sistema de Generación de Horarios

## Visión General

Sistema de generación automática de horarios óptimos para institución educativa, desarrollado en solitario como proyecto de titulación. El sistema debe presentar una beta funcional que demuestre viabilidad técnica y valor real para la institución.

---

## Arquitectura del Sistema

### Estructura de 3 Capas

El sistema se organiza en tres capas claramente diferenciadas:

1. **Data Layer (Capa de Datos)**: Gestiona el acceso a la base de datos mediante repositories y modelos ORM
2. **Business Layer (Capa de Negocio)**: Contiene la lógica de dominio, servicios y estrategias de optimización
3. **API Layer (Capa de Presentación)**: Expone la funcionalidad vía HTTP usando Django REST Framework

**Justificación de las 3 capas:**
- Dominio complejo con 6+ entidades relacionadas (Sede→Carrera→Plan→Asignatura→Sección→Horario)
- Queries complejas y repetitivas que requieren centralización
- Lógica de negocio no trivial (bitsets, detección de conflictos, optimización multi-criterio)
- Necesidad de testing aislado sin dependencias de base de datos o HTTP

### Estructura de Directorios

```
proyecto_horarios/
├── config/
│   ├── settings.py              # Configuración única con variables de entorno
│   └── urls.py                  # Enrutamiento principal
│
├── apps/
│   ├── data/                    # CAPA 1: Acceso a Datos
│   │   ├── models.py            # Todos los modelos ORM de Django
│   │   ├── repositories/
│   │   │   ├── base.py          # Repository base genérico
│   │   │   ├── staging.py       # Repository para tabla staging
│   │   │   ├── seccion.py       # Repository de secciones
│   │   │   ├── carrera.py       # Repository de carreras
│   │   │   └── horario.py       # Repository de horarios/bitsets
│   │   ├── etl/
│   │   │   ├── excel_loader.py      # Lectura de archivos Excel
│   │   │   └── data_transformer.py  # Transformación de datos
│   │   └── management/
│   │       └── commands/
│   │           └── cargar_excel.py  # Comando Django para carga
│   │
│   ├── business/                # CAPA 2: Lógica de Negocio
│   │   ├── domain/
│   │   │   ├── bitset.py        # Operaciones con bitsets
│   │   │   └── horario.py       # Objeto de dominio para horarios
│   │   ├── services/
│   │   │   ├── generador_horarios.py  # Orquestador principal
│   │   │   ├── validador.py           # Validaciones de dominio
│   │   │   └── optimizador.py         # Aplicación de estrategias
│   │   └── strategies/
│   │       ├── base.py                # Interfaz abstracta
│   │       ├── minimizar_ventanas.py  # Estrategia: menos gaps
│   │       ├── horario_temprano.py    # Estrategia: inicio temprano
│   │       └── balancear_carga.py     # Estrategia: distribución uniforme
│   │
│   └── api/                     # CAPA 3: Exposición HTTP
│       ├── views.py             # ViewSets de Django REST Framework
│       ├── serializers.py       # Serialización de datos
│       └── urls.py              # Rutas de la API
│
└── core/                        # Utilidades compartidas
    ├── exceptions.py            # Excepciones personalizadas
    ├── validators.py            # Validadores reutilizables
    └── constants.py             # Constantes del sistema
```

---

## Patrones de Diseño Implementados

### 1. Repository Pattern (Capa de Datos)

**Propósito:** Abstraer el acceso a datos y centralizar queries complejas.

**Justificación para este proyecto:**
- Queries complejas con múltiples joins se repiten en diferentes partes del código
- Necesidad de implementar caché centralizado para optimización
- Testing sin dependencias de base de datos
- El dominio justifica la abstracción (6+ entidades relacionadas)

**Repositories implementados:**

**BaseRepository:**
- Operaciones CRUD genéricas reutilizables
- Métodos: `get_by_id()`, `get_by_id_or_none()`, `create()`, `update()`, `delete()`
- Operaciones masivas: `bulk_create()`, `bulk_create_from_dicts()`, `bulk_update()`
- Helpers internos para optimización: `_apply_select_related()`, `_apply_prefetch_related()`

**StagingRepository:**
- `obtener_existentes(columnas_clave)`: Obtiene registros existentes para comparación de duplicados
- `insertar_lote(registros)`: Inserta múltiples registros eficientemente
- `limpiar_tabla()`: Vacía la tabla staging
- `existe_registro(filtros)`: Verifica existencia de un registro específico

**SeccionRepository:**
- `obtener_con_horarios(carrera_id)`: Secciones con horarios definidos, preoptimizadas
- `obtener_disponibles_para_alumno(alumno_id, periodo)`: Filtra por sede, carrera, requisitos
- `obtener_por_estructura_bitset(estructura_id)`: Secciones que usan una estructura específica
- `buscar_sin_conflictos(estructura_ids)`: Excluye secciones con conflictos precomputados

**HorarioRepository:**
- `obtener_por_bitset(bitset_value)`: Obtiene o crea estructura única por bitset
- `obtener_conflictos(estructura_id)`: Retorna IDs de estructuras en conflicto (cacheable)
- Implementa caché agresivo (TTL: 24 horas para bitsets, 1 hora para conflictos)

**CarreraRepository:**
- `obtener_por_sede(sede_id)`: Filtra carreras por sede
- `obtener_planes_activos(carrera_id)`: Planes de estudio vigentes

**Principios de implementación:**
- Repositories NO conocen de HTTP, requests o responses
- Retornan QuerySets de Django o listas de objetos
- Usan caché cuando corresponde (especialmente para conflictos precomputados)
- No duplican funcionalidad del ORM de Django sin agregar valor

### 2. Service Pattern (Capa de Negocio)

**Propósito:** Encapsular lógica de negocio compleja y orquestar operaciones entre múltiples entidades.

**Justificación para este proyecto:**
- La generación de horarios involucra múltiples entidades y validaciones
- Necesidad de reutilización desde API, comandos Django y tests
- Separación clara de responsabilidades
- Orquestación de operaciones complejas (validar→obtener→calcular→optimizar)

**Services implementados:**

**GeneradorHorariosService:**
- Responsabilidad: Orquestador principal del flujo de generación
- Método principal: `generar(alumno_id, asignaturas_ids, estrategia, max_resultados)`
- Flujo: Validar entrada → Validar dominio → Obtener secciones → Generar combinaciones → Optimizar → Formatear
- Usa: `ValidadorService`, `OptimizadorService`, `SeccionRepository`, `HorarioRepository`
- Implementa límites de exploración para evitar explosión combinatoria

**ValidadorService:**
- Responsabilidad: Todas las validaciones de dominio
- Métodos:
  - `validar_alumno(alumno_id)`: Verifica existencia y estado activo
  - `validar_asignaturas_disponibles(alumno, asignaturas_ids)`: Verifica requisitos y disponibilidad
  - `_cumple_requisitos(alumno, asignatura)`: Lógica de prerrequisitos
  - `_ya_aprobo(alumno, asignatura)`: Verifica historial académico
- Lanza excepciones específicas: `AlumnoNoExisteError`, `AsignaturaInvalidaError`, `RequisitosNoCoincidentesError`

**OptimizadorService:**
- Responsabilidad: Aplicar estrategias de optimización y rankear horarios
- Método principal: `optimizar(horarios, nombre_estrategia)`
- Métodos auxiliares:
  - `optimizar_multiple(horarios, estrategias)`: Compara múltiples estrategias
  - `listar_estrategias()`: Estrategias disponibles
  - `registrar_estrategia(nombre, estrategia)`: Agregar nuevas estrategias dinámicamente
- Mantiene registro de estrategias disponibles
- Permite extensión sin modificar código existente (Open/Closed Principle)

**Principios de implementación:**
- Services reciben parámetros Python puros (int, str, list, dict)
- Services NO conocen de HTTP, JSON, requests o responses
- Services retornan objetos Python puros o diccionarios
- Services NUNCA ejecutan queries directas, siempre usan repositories
- Services delegan operaciones complejas a otros services

### 3. Strategy Pattern (Optimización de Horarios)

**Propósito:** Encapsular diferentes algoritmos de optimización en clases intercambiables.

**Justificación para este proyecto:**
- Múltiples criterios de optimización conocidos desde el análisis
- Necesidad de agregar nuevos criterios sin modificar código existente
- Algoritmos suficientemente complejos para justificar separación
- Permitirá personalización futura por usuario

**Componentes del patrón:**

**EstrategiaOptimizacion (Interfaz Base):**
- Clase abstracta que define el contrato
- Métodos obligatorios:
  - `optimizar(horarios)`: Aplica el algoritmo y retorna horarios ordenados
  - `calcular_score(horario)`: Calcula puntuación individual (0-100)
- Método opcional: `nombre()`: Retorna identificador legible

**Estrategias Concretas Implementadas:**

**MinimizarVentanas:**
- Objetivo: Reducir tiempo muerto entre clases
- Lógica: Calcula minutos de ventanas por día, suma total
- Score: Inversamente proporcional a ventanas (0 min = 100 puntos, 360 min = 0 puntos)
- Métodos privados:
  - `_calcular_ventanas_total(horario)`: Suma ventanas de toda la semana
  - `_calcular_ventanas_por_dia(horario)`: Dict {dia: minutos_ventana}
  - `_agrupar_por_dia(horario)`: Agrupa bloques horarios por día
  - `_calcular_gap(hora_fin, hora_inicio)`: Diferencia en minutos

**HorarioTemprano:**
- Objetivo: Priorizar horarios que inician temprano en el día
- Lógica: Calcula hora promedio de inicio de clases
- Score: 08:00 = 100 puntos, 15:00 = 0 puntos, interpolación lineal
- Métodos privados:
  - `_calcular_hora_inicio_promedio(horario)`: Promedio como float (8.5 = 08:30)
  - `_calcular_hora_fin_promedio(horario)`: Para métricas adicionales
  - `_hora_a_float(hora_str)`: Conversión "HH:MM" → float

**BalancearCarga:**
- Objetivo: Distribuir clases uniformemente en la semana
- Lógica: Calcula desviación estándar de horas por día
- Score: Menor desviación = más balanceado = score más alto
- Métodos privados:
  - `_calcular_horas_por_dia(horario)`: Dict {dia: horas_totales}
  - `_calcular_desviacion(horario)`: Desviación estándar
  - `_calcular_duracion(hora_inicio, hora_fin)`: Duración en horas

**Extensiones Futuras (Post-Beta):**
- `DiasCompactos`: Preferir menos días con clases
- `EvitarDiaEspecifico`: Permitir al usuario evitar un día
- `EstrategiaCompuesta`: Combinar múltiples criterios con pesos personalizados

**Uso del patrón:**
```
OptimizadorService mantiene registro de estrategias
    ↓
Usuario selecciona estrategia por nombre
    ↓
Service obtiene instancia de estrategia
    ↓
Delega optimización a la estrategia
    ↓
Estrategia calcula scores y ordena
    ↓
Service retorna horarios optimizados
```

### 4. Factory Pattern (POSPUESTO)

**Razón para posponer:**
- Es optimización prematura sin datos de comportamiento real
- Primero se necesita observar cómo se crean y reutilizan los bitsets
- Puede no ser necesario si no hay problemas de memoria/performance

**Cuándo reconsiderar:**
- Si se detecta creación de muchos bitsets idénticos
- Si la creación de bitsets es un cuello de botella
- Si se necesitan diferentes formas de crear bitsets según contexto

### 5. Unit of Work Pattern (POSPUESTO)

**Razón para posponer:**
- Django ya maneja transacciones eficientemente con decorators (`@transaction.atomic`) y context managers
- Agregarlo ahora es complejidad innecesaria
- El ETL puede iniciar con implementación simple

**Cuándo reconsiderar:**
- Si el ETL de staging a tablas normalizadas se vuelve muy complejo
- Si se necesitan rollbacks de operaciones complejas entre múltiples tablas
- Si surgen problemas de integridad de datos no manejables con transacciones simples

---

## Sistema ETL (Extract, Transform, Load)

### Arquitectura del ETL

El sistema ETL se implementa siguiendo la separación de responsabilidades:

```
Comando Django (CLI)
    ↓
ExcelLoader (Extracción)
    ↓
DataTransformer (Transformación)
    ↓
StagingRepository (Carga)
    ↓
Base de Datos (Tabla staging)
```

### Componentes del ETL

#### 1. ExcelLoader (Extracción)

**Responsabilidades:**
- SOLO leer archivos Excel del sistema de archivos
- Validar formato básico de archivos
- Retornar DataFrames crudos sin transformaciones

**Clase: `ExcelLoader`**

**Atributos:**
- `directorio_o_archivo`: Ruta a procesar
- Validación de existencia de ruta

**Métodos públicos:**

`descubrir_archivos() → Dict[str, str]`
- Busca todos los archivos .xlsx y .xls en directorio
- Excluye archivos temporales (que inician con ~$)
- Retorna diccionario: {nombre_archivo: ruta_completa}
- Validación: Al menos un archivo válido debe existir

`leer_archivo(ruta: str) → DataFrame`
- Lee UN archivo Excel con pandas
- Parámetros: `sheet_name=0` (primera hoja), `dtype=str` (todo como string)
- Aplica `.fillna("")` para manejar valores nulos
- Valida que el archivo tenga las columnas mínimas esperadas
- Valida que tenga al menos una fila de datos (además del header)
- Retorna DataFrame sin transformaciones

`leer_todos() → Dict[str, DataFrame]`
- Itera sobre archivos descubiertos
- Llama a `leer_archivo()` para cada uno
- Maneja errores por archivo (continúa con el siguiente si uno falla)
- Retorna diccionario: {nombre_archivo: DataFrame}

**Validaciones implementadas:**
- Archivo existe y es legible
- Extensión es .xlsx o .xls
- No es archivo temporal
- Contiene columnas mínimas: "Sede", "Carrera", "Plan", "Sección", "Horario"
- Tiene al menos 1 fila de datos

**Lo que NO hace:**
- NO renombra columnas (responsabilidad del Transformer)
- NO limpia o normaliza datos (responsabilidad del Transformer)
- NO valida contenido de las celdas (responsabilidad del Transformer)
- NO inserta en base de datos (responsabilidad del Repository)

#### 2. DataTransformer (Transformación)

**Responsabilidades:**
- Recibir DataFrames crudos del loader
- Transformar y normalizar datos según reglas de negocio
- Retornar DataFrames listos para inserción en BD

**Clase: `DataTransformer`**

**Atributos:**
- `dataframe`: DataFrame crudo a transformar
- `nombre_archivo`: Metadato del origen
- `periodo_codigo`: Período académico (ej: "2025-2")

**Métodos públicos:**

`transformar() → DataFrame`
- Renombra columnas según mapeo definido:
  - "Sede" → "sede"
  - "Carrera" → "carrera"
  - "Plan" → "plan"
  - "Jornada" → "jornada"
  - "Nivel" → "nivel"
  - "Sigla" → "sigla"
  - "Asignatura" → "asignatura"
  - "Sección" → "seccion"
  - "Horario" → "horario_raw"
  - "Docente" → "docente_raw"
  - "ASIGNATURA VIRTUAL SINCRONICA" → "virtual_sincronica"
- Agrega columnas de metadatos:
  - `periodo_codigo`: Período académico
  - `fuente_archivo`: Nombre del archivo origen
- Normaliza strings: `.strip()` elimina espacios, `.upper()` convierte a mayúsculas
- Elimina duplicados: `.drop_duplicates()`
- Retorna DataFrame transformado

`validar_datos() → List[str]`
- Verifica que campos obligatorios no estén vacíos
- Valida formatos esperados (ej: formato de horario)
- Retorna lista de errores encontrados (vacía si todo OK)
- OPCIONAL para beta, útil para producción

`a_diccionarios() → List[Dict]`
- Convierte DataFrame a lista de diccionarios
- Para usar con `bulk_create_from_dicts()` del repository
- Equivalente a: `df.to_dict('records')`

**Principios de implementación:**
- Esta clase NO conoce de Django, modelos ORM o base de datos
- Opera exclusivamente con pandas DataFrames
- Todas las transformaciones de strings están aquí centralizadas
- El período puede ser parámetro o leerse de configuración

#### 3. StagingRepository (Carga)

**Responsabilidades:**
- Manejar todas las operaciones con la tabla `stg_oferta`
- Detectar duplicados comparando con datos existentes
- Insertar lotes de registros eficientemente
- Proporcionar métodos de limpieza y mantenimiento

**Métodos principales:**

`obtener_existentes(columnas_clave: List[str]) → QuerySet`
- Obtiene registros existentes de staging
- Proyecta solo las columnas especificadas (optimización)
- Usado para comparación de duplicados
- Implementación: `StagingOferta.objects.values(*columnas_clave)`

`insertar_lote(registros: List[Dict]) → int`
- Inserta múltiples registros usando `bulk_create_from_dicts()`
- Parámetros:
  - `batch_size=1000`: Tamaño de lote para inserción
  - `ignore_conflicts=False`: Por defecto falla en duplicados
- Retorna cantidad de registros insertados
- Usa transacción implícita de Django

`existe_registro(filtros: Dict) → bool`
- Verifica si existe un registro con los campos dados
- Implementación: `StagingOferta.objects.filter(**filtros).exists()`
- Útil para validaciones individuales

`limpiar_tabla() → None`
- Vacía completamente la tabla staging
- Implementación: `StagingOferta.objects.all().delete()`
- Usar con precaución, típicamente con flag `--limpiar-staging`

**Estrategia de detección de duplicados:**

Método eficiente usando sets:
```
1. Obtener TODOS los existentes de una vez (una sola query)
2. Convertir a set de tuplas para comparación O(1)
3. Filtrar registros nuevos comparando contra el set
4. Insertar solo los nuevos
```

Columnas clave para comparación:
- periodo_codigo
- plan
- seccion
- horario_raw
- docente_raw
- carrera
- sede

#### 4. Comando Django (Orquestación)

**Archivo:** `apps/data/management/commands/cargar_excel.py`

**Responsabilidades:**
- Interfaz de línea de comandos para usuarios
- Orquestar el flujo: Loader → Transformer → Repository
- Mostrar progreso y estadísticas
- Manejar errores y logging

**Clase: `Command(BaseCommand)`**

**Argumentos aceptados:**

`file_path` (posicional, requerido):
- Ruta a archivo Excel o directorio con archivos
- Ejemplo: `python manage.py cargar_excel datos/oferta.xlsx`

`--periodo` (opcional):
- Código del período académico (ej: "2025-2")
- Default: Leer de configuración o inferir de fecha actual

`--limpiar-staging` (flag, opcional):
- Si se especifica, limpia tabla staging antes de cargar
- Útil para recargas completas
- Requiere confirmación explícita del usuario

`--chunk-size` (opcional):
- Tamaño de lotes para `bulk_create`
- Default: 1000
- Rango válido: 1-10000

**Flujo de ejecución del método `handle()`:**

1. **Validar argumentos:**
   - Verificar que ruta existe
   - Validar formato de período
   - Validar chunk_size en rango permitido

2. **Instanciar componentes:**
   - `loader = ExcelLoader(file_path)`
   - `staging_repo = StagingRepository()`

3. **Opcionalmente limpiar staging:**
   - Si flag `--limpiar-staging` presente
   - Solicitar confirmación: "¿Está seguro? (s/n)"
   - `staging_repo.limpiar_tabla()`

4. **Procesar cada archivo:**
   ```
   Para cada archivo en loader.descubrir_archivos():
       a. Leer DataFrame:
          df_crudo = loader.leer_archivo(ruta)
       
       b. Transformar:
          transformer = DataTransformer(df_crudo, nombre_archivo, periodo)
          df_transformado = transformer.transformar()
       
       c. Detectar duplicados:
          - Obtener existentes de staging
          - Convertir a set para comparación eficiente
          - Filtrar solo registros nuevos
       
       d. Insertar nuevos:
          Si hay registros nuevos:
              cantidad = staging_repo.insertar_lote(registros_nuevos)
              Mostrar: "Insertadas X filas"
          Si no:
              Mostrar: "Nada nuevo que insertar"
       
       e. Mostrar estadísticas:
          - Leídas: X filas
          - Transformadas: X filas
          - Duplicados: X filas
          - Insertadas: X filas
   ```

5. **Resumen final:**
   ```
   Resumen:
   ========
   Archivos procesados: X
   Total filas nuevas insertadas: X
   Duplicados omitidos: X
   Archivos con errores: X
   Tiempo total: X.Xs
   ```

**Manejo de errores:**
- Capturar excepciones por archivo (no detener el proceso completo)
- Logging detallado de errores con stack trace
- Al final, reportar qué archivos fallaron y razón
- Usar niveles de logging: INFO para progreso, WARNING para duplicados, ERROR para fallos

**Mensajes de salida:**
```
Procesando: 20252_oferta_academica.xlsx
- Leídas: 1,234 filas
- Transformadas: 1,234 filas
- Duplicados detectados: 45 filas
- Nuevas a insertar: 1,189 filas
- Insertadas exitosamente: 1,189 filas

Procesando: 20252_oferta_vespertino.xlsx
ERROR: Archivo sin columna 'Sede' requerida

Resumen:
========
Archivos procesados: 2
Archivos exitosos: 1
Archivos con errores: 1
Total filas nuevas insertadas: 1,189
Duplicados omitidos: 45
Tiempo total: 8.3s
```

### Consideraciones de Performance

**Para procesamiento de archivos grandes:**

1. **Uso de bulk_create:**
   - Insertar en lotes de 1000 registros (configurable)
   - Significativamente más rápido que insert individual

2. **Detección eficiente de duplicados:**
   - Una sola query para obtener todos los existentes
   - Comparación en memoria usando set (O(1) por comparación)
   - NO hacer `exists()` por cada registro individual

3. **Transacciones:**
   - Usar `@transaction.atomic` para rollback automático en errores
   - Considerar transacción por archivo (no por lote) para consistencia

4. **Logging apropiado:**
   - Nivel INFO: Progreso normal
   - Nivel WARNING: Duplicados, datos anómalos
   - Nivel ERROR: Fallos de procesamiento
   - Nivel DEBUG: Detalles de transformación (solo en desarrollo)

**Ejemplo de uso de transacciones:**
```python
from django.db import transaction

@transaction.atomic
def procesar_archivo(ruta, nombre_archivo, periodo):
    # Todo o nada para este archivo
    df = loader.leer_archivo(ruta)
    df_transformado = transformer.transformar()
    registros_nuevos = filtrar_duplicados(df_transformado)
    staging_repo.insertar_lote(registros_nuevos)
    # Si cualquier paso falla, se revierte todo
```

### Extensibilidad Futura

**El diseño actual permite:**

1. **Cambiar formato de entrada:**
   - Crear `CSVLoader`, `JSONLoader` con misma interfaz
   - El resto del flujo permanece igual

2. **Agregar validaciones complejas:**
   - Extender `DataTransformer.validar_datos()`
   - Validaciones específicas por institución

3. **Procesamiento paralelo:**
   - Procesar múltiples archivos en workers paralelos
   - Usar Celery para procesamiento asíncrono

4. **Transformación de staging a tablas normalizadas:**
   - Crear `OfertaService` que lea de staging
   - Generar registros en tablas definitivas (Sede, Carrera, Seccion, etc.)
   - Implementar Unit of Work si la complejidad lo justifica

---

## Plan de Implementación por Fases

### FASE 0: Fundación (Semanas 1-2)

**Objetivo:** Establecer la base técnica del proyecto.

**Tareas:**

1. Configuración inicial del proyecto Django:
   - Crear proyecto con estructura de carpetas definida
   - Configurar `settings.py` con variables de entorno
   - Configurar conexión a base de datos MariaDB existente

2. Implementar modelos ORM:
   - Crear TODOS los modelos en `apps/data/models.py`
   - Usar `managed = False` para tablas existentes
   - Definir relaciones: ForeignKey, ManyToMany
   - Modelo específico: `StagingOferta` para tabla `stg_oferta`

3. Configurar Django Admin:
   - Registrar todos los modelos
   - Configurar `list_display`, `list_filter`, `search_fields`
   - Permitir visualización y navegación de datos

4. Implementar BaseRepository:
   - Crear `apps/data/repositories/base.py`
   - Implementar operaciones CRUD genéricas
   - Incluir métodos de optimización (`_apply_select_related`, `_apply_prefetch_related`)
   - Validaciones en operaciones masivas

5. Validación inicial:
   - Migrar modelos (si es necesario ajustar algo)
   - Verificar que admin muestra datos correctamente
   - Probar relaciones entre modelos

**Entregables:**
- Proyecto Django funcional
- Modelos ORM mapeando todas las tablas
- Admin de Django operativo
- BaseRepository implementado y documentado

**Criterios de éxito:**
- Puedes visualizar datos en el admin
- Las relaciones ForeignKey funcionan correctamente
- BaseRepository tiene tests unitarios básicos

---

### FASE 1: Sistema ETL (Semanas 3-4)

**Objetivo:** Implementar carga de datos desde Excel a tabla staging.

**Tareas:**

**Semana 3:**

1. Implementar ExcelLoader:
   - Clase en `apps/data/etl/excel_loader.py`
   - Método `descubrir_archivos()`
   - Método `leer_archivo()` con validaciones
   - Método `leer_todos()`
   - Tests unitarios con archivos de prueba

2. Implementar DataTransformer:
   - Clase en `apps/data/etl/data_transformer.py`
   - Método `transformar()` con mapeo de columnas
   - Normalización de strings
   - Eliminación de duplicados internos
   - Tests unitarios con DataFrames mock

3. Implementar StagingRepository:
   - Clase en `apps/data/repositories/staging.py`
   - Heredar de BaseRepository
   - Métodos: `obtener_existentes()`, `insertar_lote()`, `existe_registro()`, `limpiar_tabla()`
   - Tests con base de datos de prueba

**Semana 4:**

4. Implementar Comando Django:
   - Clase Command en `apps/data/management/commands/cargar_excel.py`
   - Parseo de argumentos
   - Orquestación: Loader → Transformer → Repository
   - Detección eficiente de duplicados
   - Mensajes de progreso y estadísticas
   - Manejo de errores por archivo
   - Logging detallado

5. Testing integrado del ETL:
   - Test end-to-end: archivo Excel → staging
   - Test con múltiples archivos
   - Test de detección de duplicados
   - Test de manejo de errores
   - Test con archivos malformados

6. Documentación:
   - README con instrucciones de uso del comando
   - Documentación del formato esperado de Excel
   - Ejemplos de uso

**Entregables:**
- Sistema ETL completo y funcional
- Comando `python manage.py cargar_excel` operativo
- Suite de tests del ETL con cobertura >80%
- Documentación de usuario

**Criterios de éxito:**
- Puedes cargar un archivo Excel real exitosamente
- Duplicados se detectan y omiten correctamente
- Archivos con errores no detienen el proceso completo
- Estadísticas precisas se muestran al finalizar
- Performance aceptable: <30 segundos para 5000 filas

---

### FASE 2: Repositories Específicos (Semana 5)

**Objetivo:** Implementar repositories para las entidades principales del dominio.

**Tareas:**

1. Implementar SeccionRepository:
   - Archivo: `apps/data/repositories/seccion.py`
   - Métodos principales:
     - `obtener_con_horarios(carrera_id, sede_id)`
     - `obtener_disponibles_para_alumno(alumno_id, periodo)`
     - `obtener_por_estructura_bitset(estructura_id)`
     - `buscar_sin_conflictos(estructura_ids, carrera_id)`
   - Optimizaciones con `select_related` y `prefetch_related`
   - Tests unitarios

2. Implementar HorarioRepository:
   - Archivo: `apps/data/repositories/horario.py`
   - Métodos principales:
     - `obtener_por_bitset(bitset_value)`
     - `obtener_conflictos(estructura_id)`
     - `obtener_estructura_por_id_unico(id_unico)`
   - Implementar caché con Redis (TTL: 24h para bitsets, 1h para conflictos)
   - Tests unitarios con mock de caché

3. Implementar CarreraRepository:
   - Archivo: `apps/data/repositories/carrera.py`
   - Métodos principales:
     - `obtener_por_sede(sede_id)`
     - `obtener_planes_activos(carrera_id)`
     - `obtener_con_asignaturas(carrera_id)`
   - Tests unitarios

4. Implementar AlumnoRepository (básico):
   - Archivo: `apps/data/repositories/alumno.py`
   - Métodos principales:
     - `obtener_con_historial(alumno_id)`
     - `obtener_asignaturas_aprobadas(alumno_id)`
   - Tests unitarios

5. Testing integrado:
   - Tests de integración entre repositories
   - Tests de performance con datos reales
   - Verificar que queries son eficientes (Django Debug Toolbar)

**Entregables:**
- Repositories específicos implementados
- Caché configurado y funcionando
- Tests unitarios para cada repository
- Documentación de métodos públicos

**Criterios de éxito:**
- Queries complejas centralizadas en repositories
- Número de queries por operación es óptimo (N+1 resuelto)
- Caché reduce queries repetidas significativamente
- Tests cubren casos principales y edge cases

---

### FASE 3: Algoritmo Core con Bitsets (Semanas 6-7)

**Objetivo:** Implementar la lógica central de generación de horarios sin conflictos.

**Tareas:**

**Semana 6:**

1. Implementar clase Bitset:
   - Archivo: `apps/business/domain/bitset.py`
   - Operaciones bitwise: AND, OR, XOR para detectar solapamientos
   - Conversiones: int ↔ string binario ↔ matriz de bloques
   - Métodos de utilidad para el algoritmo
   - Tests unitarios exhaustivos

2. Implementar ValidadorService:
   - Archivo: `apps/business/services/validador.py`
   - Métodos:
     - `validar_alumno(alumno_id)`
     - `validar_asignaturas_disponibles(alumno, asignaturas_ids)`
     - `_cumple_requisitos(alumno, asignatura)`
     - `_ya_aprobo(alumno, asignatura)`
   - Definir excepciones personalizadas
   - Tests con diferentes escenarios de validación

**Semana 7:**

3. Implementar GeneradorHorariosService (versión básica):
   - Archivo: `apps/business/services/generador_horarios.py`
   - Flujo completo:
     1. Validar entrada (parámetros)
     2. Validar dominio (alumno, asignaturas)
     3. Obtener secciones disponibles (repositories)
     4. Generar combinaciones sin conflictos (bitsets)
     5. Retornar combinaciones válidas (sin optimizar aún)
   - Métodos privados:
     - `_obtener_periodo_actual()`
     - `_filtrar_por_asignaturas(secciones, asignaturas_ids)`
     - `_generar_combinaciones_sin_conflictos(secciones, max_combinaciones)`
     - `_tiene_conflictos(secciones)`
     - `_extraer_estructuras_ids(secciones)`
   - Límites de exploración: máximo 10,000 combinaciones
   - SIN optimización todavía (eso es Fase 4)

4. Tests con datos reales:
   - Casos con 3-4 asignaturas
   - Casos con conflictos inevitables
   - Casos sin secciones disponibles
   - Casos con requisitos no cumplidos
   - Medición de performance

**Entregables:**
- Clase Bitset funcional con operaciones completas
- ValidadorService con todas las validaciones
- GeneradorHorariosService generando al menos UN horario válido
- Tests demostrando corrección del algoritmo

**Criterios de éxito:**
- Dado un alumno y lista de asignaturas, retorna horarios sin solapamientos
- Valida correctamente requisitos y disponibilidad
- NO retorna horarios con conflictos (0% falsos positivos)
- Algoritmo es suficientemente rápido para 4-5 asignaturas (<3 segundos)
- Tests demuestran corrección en diferentes escenarios

---

### FASE 4: Estrategias de Optimización (Semana 8)

**Objetivo:** Implementar sistema de estrategias para rankear horarios por calidad.

**Tareas:**

1. Implementar interfaz base:
   - Archivo: `apps/business/strategies/base.py`
   - Clase abstracta `EstrategiaOptimizacion`
   - Métodos obligatorios: `optimizar()`, `calcular_score()`
   - Método opcional: `nombre()`

2. Implementar MinimizarVentanas:
   - Archivo: `apps/business/strategies/minimizar_ventanas.py`
   - Lógica: calcular tiempo muerto entre clases
   - Métodos privados:
     - `_calcular_ventanas_total(horario)`
     - `_calcular_ventanas_por_dia(horario)`
     - `_agrupar_por_dia(horario)`
     - `_calcular_gap(hora_fin, hora_inicio)`
   - Tests unitarios con casos conocidos

3. Implementar HorarioTemprano:
   - Archivo: `apps/business/strategies/horario_temprano.py`
   - Lógica: priorizar inicio temprano del día
   - Métodos privados:
     - `_calcular_hora_inicio_promedio(horario)`
     - `_calcular_hora_fin_promedio(horario)`
     - `_hora_a_float(hora_str)`
   - Tests unitarios

4. Implementar BalancearCarga:
   - Archivo: `apps/business/strategies/balancear_carga.py`
   - Lógica: distribución uniforme de clases en la semana
   - Métodos privados:
     - `_calcular_horas_por_dia(horario)`
     - `_calcular_desviacion(horario)`
     - `_calcular_duracion(hora_inicio, hora_fin)`
   - Tests unitarios

5. Implementar OptimizadorService:
   - Archivo: `apps/business/services/optimizador.py`
   - Registro de estrategias disponibles
   - Método `optimizar(horarios, nombre_estrategia)`
   - Método `optimizar_multiple(horarios, estrategias)` para comparación
   - Método `registrar_estrategia(nombre, estrategia)` para extensión
   - Tests con estrategias mock

6. Integrar optimización en GeneradorHorariosService:
   - Agregar parámetro `estrategia` al método `generar()`
   - Llamar a OptimizadorService después de generar combinaciones
   - Retornar solo los mejores N resultados (default: 10)

7. Tests de integración:
   - Verificar que el orden cambia según estrategia
   - Comparar múltiples estrategias con mismos horarios
   - Validar que scores son consistentes

**Entregables:**
- Sistema de estrategias completo y funcional
- Tres estrategias concretas implementadas
- OptimizadorService orquestando estrategias
- Tests demostrando corrección de cada estrategia

**Criterios de éxito:**
- Horarios se ordenan correctamente según criterio seleccionado
- Scores son consistentes y predecibles
- Usuario puede elegir estrategia al generar horarios
- Agregar nueva estrategia no requiere modificar código existente
- Tests cubren edge cases (ej: un solo horario, todos con mismo score)

---

### FASE 5: API REST (Semana 9)

**Objetivo:** Exponer funcionalidad vía HTTP usando Django REST Framework.

**Tareas:**

1. Configurar Django REST Framework:
   - Instalar dependencias
   - Agregar a `INSTALLED_APPS`
   - Configurar settings (pagination, authentication, renderers)
   - Configurar CORS básico

2. Implementar serializers:
   - Archivo: `apps/api/serializers.py`
   - `SeccionSerializer`: Serialización de secciones con horarios anidados
   - `HorarioSerializer`: Serialización de bloques horarios
   - `GenerarHorarioInputSerializer`: Validación de input para generación
   - `HorarioGeneradoSerializer`: Respuesta con horarios optimizados
   - `EstrategiaSerializer`: Lista de estrategias disponibles

3. Implementar ViewSets:
   - Archivo: `apps/api/views.py`
   - `GenerarHorarioViewSet`:
     - Acción: `POST /api/generar-horario/`
     - Input: alumno_id, asignaturas_ids, estrategia (opcional)
     - Llama a GeneradorHorariosService
     - Retorna horarios optimizados serializados
     - Manejo de errores con códigos HTTP apropiados
   - `SeccionViewSet`:
     - `GET /api/secciones/`: Lista secciones con filtros
     - Filtros: carrera, sede, periodo
     - Paginación
   - `EstrategiaViewSet`:
     - `GET /api/estrategias/`: Lista estrategias disponibles
     - Retorna: nombre, descripción, parámetros

4. Configurar URLs:
   - Archivo: `apps/api/urls.py`
   - Registrar ViewSets con router de DRF
   - Configurar rutas de API versionada (v1)

5. Manejo de errores:
   - Excepciones personalizadas → respuestas HTTP
   - `AlumnoNoExisteError` → 404
   - `AsignaturaInvalidaError` → 400
   - `RequisitosNoCoincidentesError` → 400
   - Errores internos → 500 con mensaje genérico

6. Documentación Swagger:
   - Instalar drf-spectacular
   - Configurar generación automática de schema
   - Agregar descripciones a endpoints
   - Endpoint: `GET /api/docs/`

7. Tests de API:
   - Tests de endpoints con APIClient
   - Tests de validación de input
   - Tests de respuestas exitosas
   - Tests de errores

**Entregables:**
- API REST funcional con DRF
- Documentación Swagger automática
- Tests de integración de API

**Criterios de éxito:**
- Endpoint `POST /api/generar-horario/` funciona desde Postman/curl
- Errores retornan mensajes claros con códigos HTTP correctos
- Documentación Swagger es navegable y completa
- Tests de API cubren casos principales
- CORS configurado para permitir integración con frontend

---

### FASE 6: Optimizaciones de Performance (Semana 10)

**Objetivo:** Hacer el sistema usable a escala real con datos institucionales.

**Tareas:**

1. Configurar caché con Redis:
   - Instalar y configurar Redis
   - Configurar Django para usar Redis como backend de caché
   - Implementar caché en repositories críticos:
     - Conflictos precomputados (TTL: 24 horas)
     - Secciones disponibles por alumno (TTL: 30 minutos)
     - Planes de estudio activos (TTL: 24 horas)
   - Estrategia de invalidación de caché

2. Optimizar queries de base de datos:
   - Agregar índices en columnas críticas:
     - Índice compuesto: (sede_id, carrera_id, periodo)
     - Índice en estructura_id para tabla de conflictos
     - Índice en bitset para estructuras de horario
   - Verificar uso de `select_related` y `prefetch_related`
   - Usar Django Debug Toolbar para identificar queries lentas
   - Eliminar queries N+1

3. Implementar límites y paginación:
   - Límite de exploración: máximo 10,000 combinaciones evaluadas
   - Si se excede, retornar mejores encontrados hasta ese punto
   - Paginación en endpoints de listado:
     - `/api/secciones/`: 50 por página
     - Usar cursor pagination para mejor performance

4. Implementar poda temprana en generación:
   - Filtrar secciones por sede/carrera ANTES de generar combinaciones
   - Heurísticas de corte: si score parcial es muy bajo, podar rama
   - Pre-filtrar secciones sin horarios definidos
   - Excluir asignaturas con requisitos no cumplidos antes de combinar

5. Logging y monitoreo:
   - Configurar logging estructurado
   - Logear operaciones lentas (>2 segundos)
   - Logear errores con contexto completo
   - Métricas: tiempo de respuesta, cantidad de queries, combinaciones evaluadas

6. Tests de performance:
   - Tests con dataset real de la institución
   - Medir tiempos de respuesta con diferentes cantidades de secciones
   - Tests de carga: múltiples requests concurrentes
   - Identificar y resolver cuellos de botella

**Entregables:**
- Sistema con caché Redis funcionando
- Índices de BD optimizados
- Performance mejorada significativamente
- Logging estructurado implementado

**Criterios de éxito:**
- Tiempo de respuesta <5 segundos para caso típico (4-6 asignaturas, 100+ secciones)
- Caché reduce queries a BD en >70%
- Sistema maneja 100+ secciones sin problemas
- Queries optimizadas (máximo 10 queries por request de generación)
- Logs permiten debugging eficiente

---

### FASE 7: Testing, Refinamiento y Preparación Beta (Semana 11)

**Objetivo:** Asegurar calidad del sistema y preparar para demo institucional.

**Tareas:**

1. Suite de tests completa:
   - Tests unitarios de todos los componentes
   - Tests de integración end-to-end
   - Tests de performance con datos reales
   - Cobertura de código >70% en business y data layers
   - Configurar pytest y coverage

2. Manejo robusto de casos edge:
   - Asignaturas sin secciones disponibles → mensaje claro
   - Alumno con requisitos no cumplidos → indicar qué falta
   - Imposible generar horario sin conflictos → sugerencias
   - Datos incompletos en staging → validaciones y mensajes
   - Errores de conexión a BD o caché → fallback graceful

3. Documentación completa:
   - README principal con:
     - Descripción del proyecto
     - Arquitectura del sistema
     - Instrucciones de instalación
     - Guía de uso
   - Documentación de API en Swagger
   - Documentación técnica:
     - Patrones de diseño aplicados
     - Decisiones de arquitectura
     - Diagramas de flujo
   - Guía para desarrolladores:
     - Cómo agregar nuevas estrategias
     - Cómo extender repositories
     - Convenciones de código

4. Script de carga masiva para demo:
   - Script que carga datos de ejemplo
   - Genera secciones, horarios, conflictos precomputados
   - Crea usuarios de prueba (alumnos con historiales)
   - Datos representativos de casos reales

5. Refinamiento de UX de API:
   - Mensajes de error descriptivos y accionables
   - Respuestas consistentes en formato
   - Códigos de estado HTTP apropiados
   - Tiempos de respuesta aceptables

6. Validación con stakeholders:
   - Demo del sistema con datos reales
   - Recopilar feedback
   - Identificar casos de uso no cubiertos
   - Ajustes según prioridades institucionales

**Entregables:**
- Suite de tests completa con buena cobertura
- Documentación exhaustiva
- Sistema estable sin crashes
- Script de demo funcional
- Feedback de stakeholders documentado

**Criterios de éxito:**
- Tests pasan consistentemente
- Cobertura de código >70%
- Sistema maneja errores gracefully sin crashes
- Documentación es clara y completa
- Demo es exitosa con stakeholders
- Casos edge tienen mensajes útiles

---

### FASE 8: Deploy y Producción (Semana 12)

**Objetivo:** Desplegar sistema en ambiente de pruebas accesible para la institución.

**Tareas:**

1. Preparar configuración de producción:
   - Separar settings con variables de entorno
   - Archivo `.env.example` con todas las variables requeridas
   - Configuración de seguridad:
     - `DEBUG=False`
     - `ALLOWED_HOSTS` configurado
     - `SECRET_KEY` desde variable de entorno
     - HTTPS forzado
     - CORS restrictivo

2. Configurar servidor de producción:
   - Opciones: Heroku, Railway, DigitalOcean, VPS propio
   - Instalar dependencias del sistema
   - Configurar servidor web (Gunicorn + Nginx)
   - Configurar archivos estáticos

3. Configurar base de datos de producción:
   - MariaDB en servidor o servicio cloud
   - Backup automatizado diario
   - Configurar pooling de conexiones
   - Tunning de parámetros de BD

4. Configurar Redis de producción:
   - Redis en servidor o servicio cloud (ej: Redis Labs)
   - Configurar persistencia
   - Configurar límites de memoria

5. SSL/HTTPS:
   - Obtener certificado (Let's Encrypt si es VPS propio)
   - Configurar redirección HTTP → HTTPS
   - Verificar que API funciona con HTTPS

6. Monitoring y logging:
   - Configurar Sentry para tracking de errores
   - Configurar logs centralizados
   - Monitoreo de uptime
   - Alertas por errores críticos

7. CI/CD básico:
   - Configurar GitHub Actions o GitLab CI
   - Pipeline: tests → deploy
   - Deploy automático en push a rama main (opcional)

8. Backup y recuperación:
   - Backup diario de base de datos
   - Backup de código y configuración
   - Procedimiento de rollback documentado
   - Plan de recuperación ante desastres

9. Entrenamiento y entrega:
   - Sesión de entrenamiento con administradores
   - Documentación de operación:
     - Cómo cargar nuevos datos
     - Cómo verificar logs
     - Qué hacer ante errores comunes
   - Procedimientos de mantenimiento

**Entregables:**
- Sistema desplegado y accesible públicamente
- URL funcional para API y documentación
- Backup automatizado configurado
- Documentación de operación
- Sesión de entrenamiento realizada

**Criterios de éxito:**
- Sistema es accesible desde internet con HTTPS
- Performance es similar o mejor que en desarrollo
- Institución puede realizar pruebas sin asistencia
- Errores se rastrean automáticamente en Sentry
- Backup se ejecuta diariamente sin fallas
- Documentación de operación es clara y completa

---

## Restricciones y Consideraciones del Dominio

### Restricciones Institucionales

**Restricciones de Alumno:**
- Un alumno está inscrito en una sola sede
- No puede tomar asignaturas fuera de su carrera/sede
- Debe cumplir requisitos (prerrequisitos) definidos en el plan de estudio
- No puede inscribir asignaturas ya aprobadas

**Restricciones de Carrera y Plan:**
- Una sede tiene muchas carreras
- Carreras pueden existir en varias sedes (mismo nombre, diferente código)
- Cada carrera tiene uno o más planes de estudio activos
- Planes definen asignaturas y requisitos por semestre
- Asignaturas pueden repetirse (mismo nombre/siglas) entre planes → se manejan con claves foráneas

**Restricciones de Sección:**
- Asignaturas tienen secciones (distintos horarios/profesores)
- Secciones a veces carecen de horario definido → deben excluirse
- Secciones a veces carecen de profesor asignado → permitido pero registrado
- Una sección pertenece a una sede específica

**Restricciones de Modalidad:**
- Modalidades: diurno, vespertino, online
- Algunas carreras/cursos son mixtos (permiten múltiples modalidades)
- Filtrado por modalidad debe ser configurable por institución

**Restricciones de Profesor:**
- Profesores pertenecen a sedes
- Nombre de profesor desnormalizado en sección (limitación de datos institucionales)
- No se puede distinguir profesores homónimos entre sedes

### Complejidad Computacional

**Naturaleza del problema:**
- Generación de horarios óptimos es NP-completo
- Con N asignaturas y M secciones promedio por asignatura: M^N combinaciones posibles
- Ejemplo: 5 asignaturas con 6 secciones cada una = 6^5 = 7,776 combinaciones
- Ejemplo extremo: 7 asignaturas con 10 secciones = 10^7 = 10,000,000 combinaciones

**Estrategias de mitigación:**

1. **Poda temprana:**
   - Filtrar secciones por sede del alumno ANTES de combinar
   - Filtrar por requisitos cumplidos ANTES de combinar
   - Filtrar por modalidad ANTES de combinar
   - Excluir secciones sin horarios ANTES de combinar
   - Reducción típica: 70-80% del espacio de búsqueda

2. **Límites de exploración:**
   - Máximo 10,000 combinaciones evaluadas
   - Si se excede, retornar mejores encontradas hasta ese momento
   - Informar al usuario si el límite fue alcanzado

3. **Detección temprana de conflictos:**
   - Usar bitsets para verificación O(1) de solapamientos
   - Tabla de conflictos precomputados
   - Caché de conflictos en Redis (TTL: 24 horas)

4. **Heurísticas de corte:**
   - Si score parcial de combinación es menor a 50% del mejor score completo encontrado, podar
   - Ordenar secciones por "conflictividad" antes de combinar
   - Priorizar exploración de combinaciones prometedoras

5. **Límites por configuración:**
   - Para beta: máximo 6-7 asignaturas por generación
   - En producción: considerar procesamiento asíncrono para casos complejos
   - Timeout de 30 segundos por request

### Calidad y Completitud de Datos

**Problemas conocidos:**

1. **Secciones sin horarios:**
   - Causa: Datos incompletos en sistema institucional
   - Solución: Excluir automáticamente, registrar en logs

2. **Secciones sin profesor:**
   - Causa: Asignación posterior a la carga
   - Solución: Permitir, mostrar como "Por asignar"

3. **Inconsistencias en horarios:**
   - Formato no estandarizado en algunos casos
   - Solución: Validación estricta en ETL, rechazar formato inválido

4. **Duplicados en staging:**
   - Múltiples cargas del mismo período
   - Solución: Detección automática por columnas clave

5. **Cambios durante el semestre:**
   - Secciones agregadas o modificadas después de carga inicial
   - Solución: Permitir recargas incrementales, actualizar caché

**Estrategia de validación:**
- Validación en tres niveles:
  1. ETL: Validar formato y campos requeridos
  2. Repositories: Validar integridad referencial
  3. Services: Validar reglas de negocio

**Comunicación con institución:**
- Documentar formato esperado de Excel
- Reportar anomalías detectadas en cada carga
- Proveer estadísticas de calidad de datos

---

## Criterios de Éxito de la Beta

### Criterios Funcionales

1. **Generación correcta de horarios:**
   - Genera al menos UN horario válido para cualquier alumno con asignaturas disponibles
   - CERO falsos positivos: no retorna horarios con conflictos
   - Respeta todos los requisitos de asignaturas
   - Filtra correctamente por sede/carrera

2. **Optimización efectiva:**
   - Horarios se ordenan correctamente según criterio seleccionado
   - Diferentes estrategias producen ordenes diferentes y predecibles
   - Scores son consistentes y comprensibles

3. **Validaciones robustas:**
   - Detecta y reporta claramente alumnos inactivos
   - Detecta y reporta asignaturas con requisitos no cumplidos
   - Detecta y reporta casos sin solución posible

4. **Carga de datos confiable:**
   - ETL carga datos de Excel sin pérdida de información
   - Duplicados se detectan y omiten correctamente
   - Errores en archivos no detienen el proceso completo

### Criterios No Funcionales

1. **Performance:**
   - Respuesta <5 segundos para caso típico (4-6 asignaturas, 100 secciones)
   - Respuesta <15 segundos para caso complejo (7 asignaturas, 150 secciones)
   - ETL procesa 5,000 filas en <30 segundos
   - Sistema maneja 10 usuarios concurrentes sin degradación

2. **Estabilidad:**
   - No crashes ante entradas inesperadas
   - Errores retornan mensajes útiles
   - Sistema se recupera de fallas de caché o BD temporales
   - Logs permiten debugging eficiente

3. **Mantenibilidad:**
   - Código testeable y con tests
   - Arquitectura clara y documentada
   - Patrones de diseño aplicados correctamente
   - Fácil agregar nuevas estrategias o validaciones

4. **Usabilidad de API:**
   - Endpoints intuitivos y bien documentados
   - Errores con códigos HTTP correctos y mensajes claros
   - Documentación Swagger completa y navegable
   - Respuestas en formato consistente

### Criterios de Presentación

1. **Demo funcional:**
   - Sistema desplegado y accesible
   - Demo en vivo sin errores
   - Casos de uso reales demostrados
   - Datos institucionales reales procesados

2. **Documentación:**
   - README claro con instrucciones
   - Documentación técnica de arquitectura
   - Documentación de API completa
   - Guía de operación para administradores

3. **Valor demostrado:**
   - Ahorro de tiempo vs. generación manual
   - Calidad superior de horarios (menos ventanas, mejor distribución)
   - Cantidad de opciones generadas por alumno
   - Satisfacción de usuarios piloto

---

## Riesgos y Mitigaciones

### Riesgo 1: Explosión Combinatoria

**Descripción:** Con muchas asignaturas y secciones, las combinaciones crecen exponencialmente.

**Impacto:** Alto - Sistema inusable para casos reales

**Probabilidad:** Alta

**Mitigaciones:**
- Poda temprana agresiva (filtros por sede, requisitos, modalidad)
- Límite estricto de 10,000 combinaciones evaluadas
- Heurísticas de corte basadas en scores parciales
- Para beta: limitar a 6-7 asignaturas máximo
- Considerar algoritmos de búsqueda heurística (post-beta)

**Plan de contingencia:**
- Si el límite es alcanzado frecuentemente, reducir espacio de búsqueda con filtros más agresivos
- Considerar procesamiento asíncrono con Celery
- Permitir al usuario refinar selección de asignaturas

### Riesgo 2: Datos Incompletos o Inconsistentes

**Descripción:** Secciones sin horarios, formatos inconsistentes, duplicados.

**Impacto:** Medio - Afecta calidad de resultados

**Probabilidad:** Alta (conocido por análisis previo)

**Mitigaciones:**
- Validación estricta en ETL con rechazo de datos inválidos
- Filtros que excluyen secciones sin datos críticos
- Logging detallado de anomalías detectadas
- Reportes de calidad de datos para institución
- Comunicación clara sobre requisitos de formato

**Plan de contingencia:**
- Documentar formato esperado exhaustivamente
- Proveer herramienta de validación de Excel antes de carga
- Trabajar con institución para mejorar calidad de datos en origen
- Si calidad es muy baja, considerar proceso de limpieza manual asistido

### Riesgo 3: Tiempo de Desarrollo Insuficiente

**Descripción:** Eres un solo desarrollador con 12 semanas de tiempo disponible.

**Impacto:** Alto - Beta incompleta o de baja calidad

**Probabilidad:** Media

**Mitigaciones:**
- Plan de 12 semanas con fases incrementales claramente definidas
- Priorización implacable: beta funcional > perfección
- Cada fase entrega valor demostrable
- Evitar sobre-ingeniería y optimizaciones prematuras
- Aceptar deuda técnica manejable (documentada)
- Eliminar features no críticas (autenticación compleja, UI web, historial)

**Plan de contingencia:**
- Si se detecta retraso en Fase 3-4: reducir cantidad de estrategias a 2
- Si se detecta retraso en Fase 5-6: simplificar API a endpoints mínimos
- Si se detecta retraso en Fase 7-8: deploy en ambiente local en lugar de cloud
- Mantener comunicación constante con tutor para ajustar alcance

### Riesgo 4: Performance Insuficiente

**Descripción:** Sistema demasiado lento para ser usable con datos reales.

**Impacto:** Alto - Sistema no adoptable

**Probabilidad:** Media

**Mitigaciones:**
- Medición de performance desde Fase 3
- Implementación de caché en Fase 6
- Optimización de queries con índices y select_related
- Límites de exploración estrictos
- Detección temprana de cuellos de botella con profiling

**Plan de contingencia:**
- Si performance es insuficiente: implementar procesamiento asíncrono con Celery
- Reducir cantidad máxima de asignaturas soportadas
- Agregar más índices en base de datos
- Considerar pre-cálculo de combinaciones frecuentes
- Escalar verticalmente servidor de BD o caché

### Riesgo 5: Integración con Sistema Institucional

**Descripción:** Requisitos técnicos específicos no anticipados de la institución.

**Impacto:** Medio - Requiere trabajo adicional de integración

**Probabilidad:** Baja

**Mitigaciones:**
- Arquitectura REST estándar facilita integración
- Documentación clara de API desde el inicio
- Comunicación temprana sobre requerimientos técnicos
- API versionada (v1) para futuras modificaciones
- CORS configurable para permitir integración frontend

**Plan de contingencia:**
- Si requieren autenticación específica: implementar OAuth2 o JWT
- Si requieren formato específico: crear serializers personalizados
- Si requieren webhooks: agregar sistema de notificaciones
- Presupuestar 1-2 semanas adicionales para integración

---

## Métricas de Éxito y Monitoreo

### Métricas Durante Desarrollo

**Métricas de código:**
- Cobertura de tests: objetivo >70% en business y data layers
- Complejidad ciclomática: mantener <10 en métodos críticos
- Número de queries por request: objetivo <10 para generación de horarios
- Tiempo de ejecución de tests: mantener <2 minutos suite completa

**Métricas de performance:**
- Tiempo de respuesta promedio por generación: objetivo <5 segundos
- Percentil 95 de tiempo de respuesta: objetivo <10 segundos
- Hits de caché: objetivo >80% para conflictos precomputados
- Queries duplicadas eliminadas: objetivo 100%

**Métricas de calidad de datos:**
- Porcentaje de registros cargados exitosamente: objetivo >95%
- Porcentaje de duplicados detectados: métrica informativa
- Secciones sin horarios: objetivo <5%
- Errores de formato en ETL: objetivo <2%

### Métricas en Producción

**Métricas de uso:**
- Requests por día de generación de horarios
- Usuarios únicos por semana
- Horarios generados exitosamente vs. fallidos
- Estrategias más utilizadas

**Métricas de performance:**
- Tiempo de respuesta promedio
- Tiempo de respuesta percentil 95
- Tasa de error (5xx): objetivo <1%
- Uptime: objetivo >99%

**Métricas de calidad:**
- Tasa de generación exitosa: objetivo >90%
- Promedio de horarios retornados por request: métrica informativa
- Casos sin solución posible: métrica informativa para mejorar
- Satisfacción de usuarios (encuesta): objetivo >4/5

### Monitoreo y Alertas

**Alertas críticas (respuesta inmediata):**
- Tasa de error >5% en últimos 5 minutos
- Tiempo de respuesta >30 segundos en percentil 95
- Caída de base de datos o Redis
- Uptime <99% en última hora

**Alertas de advertencia (revisión en 24h):**
- Tasa de error >2% en última hora
- Queries lentas (>2 segundos) detectadas
- Uso de memoria >80%
- Disco >85% de capacidad

**Métricas de negocio:**
- Porcentaje de generaciones sin resultados (alto puede indicar problema)
- Estrategias nunca utilizadas (candidatas a eliminación)
- Asignaturas frecuentemente en combinaciones sin solución

---

## Tecnologías y Dependencias

### Stack Tecnológico

**Backend:**
- Python 3.10+
- Django 4.2 LTS
- Django REST Framework 3.14+
- MariaDB 10.6+ (base de datos existente)

**Librerías Python:**
- pandas: Procesamiento de Excel y DataFrames
- openpyxl: Lectura de archivos .xlsx
- redis-py: Cliente de Redis para caché
- python-decouple: Manejo de variables de entorno
- gunicorn: Servidor WSGI para producción

**Caché y Persistencia:**
- Redis 7.0+: Caché de conflictos, secciones, estructuras

**Testing:**
- pytest: Framework de testing
- pytest-django: Integración Django con pytest
- pytest-cov: Cobertura de código
- factory-boy: Generación de datos de prueba
- faker: Datos aleatorios para tests

**Documentación:**
- drf-spectacular: Generación automática de OpenAPI/Swagger

**Deployment:**
- Docker (opcional): Containerización
- Nginx: Servidor web y reverse proxy
- Supervisor o systemd: Gestión de procesos

**Monitoring (producción):**
- Sentry: Tracking de errores
- Django Debug Toolbar: Análisis de queries (solo desarrollo)

### Dependencias del Sistema

**En servidor de producción:**
- Sistema operativo: Ubuntu 22.04 LTS o similar
- Python 3.10+
- MariaDB client libraries
- Redis server o acceso a Redis cloud

**Puertos requeridos:**
- 80: HTTP (redirige a HTTPS)
- 443: HTTPS
- 3306: MariaDB (solo interno)
- 6379: Redis (solo interno)

### Configuración de Desarrollo

**Variables de entorno requeridas:**
```
DJANGO_SECRET_KEY=<secret_key>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

DATABASE_NAME=sistema_horario
DATABASE_USER=root
DATABASE_PASSWORD=<password>
DATABASE_HOST=127.0.0.1
DATABASE_PORT=3306

REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

CORS_ALLOWED_ORIGINS=http://localhost:3000
```

**Instalación de dependencias:**
```bash
pip install -r requirements.txt
```

**Archivo requirements.txt:**
```
Django==4.2.7
djangorestframework==3.14.0
django-cors-headers==4.3.0
django-redis==5.4.0
redis==5.0.1
pandas==2.1.3
openpyxl==3.1.2
python-decouple==3.8
mariadb==1.1.8
drf-spectacular==0.27.0
gunicorn==21.2.0

# Testing
pytest==7.4.3
pytest-django==4.7.0
pytest-cov==4.1.0
factory-boy==3.3.0
faker==20.1.0

# Development
django-debug-toolbar==4.2.0
ipython==8.18.1
```

---

## Convenciones de Código

### Estilo General

**Seguir PEP 8:**
- Líneas máximo 120 caracteres
- 4 espacios para indentación
- 2 líneas en blanco entre clases y funciones de nivel superior
- 1 línea en blanco entre métodos de clase

**Nombres:**
- Clases: `PascalCase` (ej: `GeneradorHorariosService`)
- Funciones y métodos: `snake_case` (ej: `generar_horarios`)
- Constantes: `UPPER_SNAKE_CASE` (ej: `MAX_COMBINACIONES`)
- Variables privadas: `_prefijo` (ej: `_calcular_score`)

**Imports:**
- Orden: stdlib, third-party, local
- Agrupados y separados por línea en blanco
- Absolutos preferidos sobre relativos

**Docstrings:**
- Todas las clases públicas y métodos públicos
- Formato: Google style o NumPy style
- Incluir: descripción, Args, Returns, Raises, Examples (cuando sea útil)

### Convenciones Específicas del Proyecto

**Repositories:**
```python
class MiRepository(BaseRepository[MiModelo]):
    """
    Repository para [descripción breve].
    
    Responsabilidades:
    - [Lista de responsabilidades]
    """
    
    def __init__(self):
        super().__init__(MiModelo)
    
    def metodo_publico(self, param: tipo) -> tipo_retorno:
        """Descripción del método."""
        pass
    
    def _metodo_privado(self):
        """Helper interno."""
        pass
```

**Services:**
```python
class MiService:
    """
    Service responsable de [descripción].
    
    Orquesta operaciones entre:
    - [Lista de componentes que usa]
    """
    
    def __init__(self):
        self.repo_a = RepositoryA()
        self.repo_b = RepositoryB()
    
    def operacion_principal(self, param: tipo) -> dict:
        """
        Descripción de la operación.
        
        Args:
            param: Descripción del parámetro
            
        Returns:
            Dict con estructura:
            {
                'campo1': valor,
                'campo2': valor
            }
            
        Raises:
            ExcepcionEspecifica: Cuando ocurre X
        """
        pass
```

**Strategies:**
```python
class MiEstrategia(EstrategiaOptimizacion):
    """
    Estrategia que [descripción del criterio de optimización].
    
    Lógica:
    - [Explicación del algoritmo]
    
    Score:
    - [Descripción de cómo se calcula el score]
    """
    
    def optimizar(self, horarios: List[Dict]) -> List[Dict]:
        """Implementación requerida por interfaz."""
        pass
    
    def calcular_score(self, horario: Dict) -> float:
        """Implementación requerida por interfaz."""
        pass
```

**Excepciones:**
```python
# En core/exceptions.py
class BaseError(Exception):
    """Excepción base del sistema."""
    pass

class AlumnoNoExisteError(BaseError):
    """Lanzada cuando un alumno no existe en el sistema."""
    pass
```

**Tests:**
```python
class TestMiComponente:
    """Tests para [componente]."""
    
    def setup_method(self):
        """Se ejecuta antes de cada test."""
        self.componente = MiComponente()
    
    def test_caso_exitoso(self):
        """Debe [descripción de qué debe hacer]."""
        # Arrange
        input_data = ...
        
        # Act
        resultado = self.componente.metodo(input_data)
        
        # Assert
        assert resultado == esperado
    
    def test_caso_error(self):
        """Debe lanzar excepción cuando [condición]."""
        with pytest.raises(MiExcepcion):
            self.componente.metodo(datos_invalidos)
```

### Manejo de Errores

**Principios:**
- Fallar rápido (fail fast) en validaciones
- Excepciones específicas mejor que genéricas
- Siempre capturar excepciones en boundaries (views, commands)
- Logging antes de relanzar excepciones

**Jerarquía de excepciones:**
```
BaseError
├── ValidationError
│   ├── AlumnoNoExisteError
│   ├── AsignaturaInvalidaError
│   └── RequisitosNoCoincidentesError
├── DataError
│   ├── RepositoryError
│   └── EntityNotFoundError
└── BusinessError
    └── NoHorariosPosiblesError
```

**Uso en código:**
```python
# En service
def validar_alumno(self, alumno_id: int):
    alumno = self.alumno_repo.get_by_id_or_none(alumno_id)
    if not alumno:
        raise AlumnoNoExisteError(f"Alumno {alumno_id} no encontrado")
    if not alumno.activo:
        raise ValidationError(f"Alumno {alumno_id} está inactivo")
    return alumno

# En view
def create(self, request):
    try:
        resultado = self.service.generar(...)
        return Response(resultado)
    except AlumnoNoExisteError as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_404_NOT_FOUND
        )
    except ValidationError as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        logger.error(f"Error inesperado: {e}", exc_info=True)
        return Response(
            {'error': 'Error interno del servidor'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
```

---

## Decisiones de Arquitectura Documentadas

### ADR 001: Uso de Repository Pattern

**Contexto:**
Django ORM ya proporciona abstracción de base de datos. Se debate si agregar una capa adicional de repositories.

**Decisión:**
Implementar Repository Pattern para entidades principales (Seccion, Horario, Carrera, Staging).

**Razones:**
- Queries complejas con múltiples joins se repiten en varios lugares
- Necesidad de caché centralizado para conflictos precomputados
- Facilita testing al poder mockear repositories en lugar de ORM
- El dominio complejo (6+ entidades relacionadas) justifica la abstracción

**Consecuencias:**
- Positivas: Código más testeable, queries centralizadas, caché consistente
- Negativas: Capa adicional de complejidad, curva de aprendizaje
- Mitigación: No crear repositories para todas las entidades, solo las críticas

### ADR 002: Tres Estrategias de Optimización Iniciales

**Contexto:**
Se podrían implementar muchas estrategias de optimización desde el inicio.

**Decisión:**
Implementar solo tres estrategias para la beta: MinimizarVentanas, HorarioTemprano, BalancearCarga.

**Razones:**
- Son las más solicitadas según análisis de usuarios
- Demuestran variedad de criterios (temporal, distribucional)
- Tiempo limitado de desarrollo (un solo desarrollador)
- Strategy Pattern permite agregar más después sin modificar código

**Consecuencias:**
- Positivas: Entrega en tiempo, demuestra extensibilidad del patrón
- Negativas: Usuarios pueden solicitar criterios no implementados
- Mitigación: Documentar cómo agregar nuevas estrategias, implementar post-beta según demanda

### ADR 003: Límite de 10,000 Combinaciones Evaluadas

**Contexto:**
La explosión combinatoria puede hacer el algoritmo impracticable para casos con muchas asignaturas.

**Decisión:**
Establecer un límite estricto de 10,000 combinaciones evaluadas por generación de horario.

**Razones:**
- Garantiza tiempo de respuesta aceptable (<30 segundos)
- Número suficiente para cubrir mayoría de casos reales
- Evita timeout en servidor web
- Poda temprana reduce significativamente el espacio de búsqueda

**Consecuencias:**
- Positivas: Performance predecible, no timeouts
- Negativas: Puede no explorar todo el espacio en casos complejos
- Mitigación: Informar al usuario si se alcanzó el límite, sugerir refinar selección

### ADR 004: Caché con TTL Diferenciado

**Contexto:**
Diferentes tipos de datos tienen diferentes frecuencias de cambio.

**Decisión:**
Implementar caché con Redis usando TTL diferenciado según tipo de dato:
- Conflictos precomputados: 24 horas
- Bitsets/estructuras: 24 horas
- Secciones disponibles por alumno: 30 minutos
- Planes de estudio activos: 24 horas

**Razones:**
- Conflictos y bitsets prácticamente no cambian durante un semestre
- Secciones pueden cambiar (agregarse/modificarse)
- Balance entre performance y frescura de datos

**Consecuencias:**
- Positivas: Reducción >70% de queries a BD, performance mejorada
- Negativas: Datos potencialmente desactualizados hasta TTL expira
- Mitigación: Endpoint de invalidación de caché para administradores

### ADR 005: Posponer Factory y Unit of Work Patterns

**Contexto:**
Los patrones Factory (para bitsets) y Unit of Work (para ETL) podrían implementarse desde el inicio.

**Decisión:**
Posponer implementación hasta que se demuestre necesidad real basada en datos de uso.

**Razones:**
- Optimización prematura sin evidencia de necesidad
- Tiempo limitado de desarrollo
- Django ya maneja transacciones adecuadamente
- No se ha observado problema de memoria con bitsets en pruebas iniciales

**Consecuencias:**
- Positivas: Desarrollo más rápido, código más simple inicialmente
- Negativas: Puede requerir refactoring si se identifican problemas
- Mitigación: Documentar decisión, monitorear métricas relevantes en producción

---

## Glosario de Términos

**Asignatura:**
Curso o materia definida en un plan de estudio. Tiene código, nombre, créditos y puede tener requisitos (prerrequisitos).

**Bitset:**
Representación binaria de un horario semanal donde cada bit representa un bloque de 10 minutos. Permite detección rápida (O(1)) de solapamientos mediante operaciones AND.

**Carrera:**
Programa de estudios de una institución (ej: Ingeniería Civil, Psicología). Una carrera pertenece a una sede y tiene uno o más planes de estudio.

**Combinación:**
Conjunto de secciones, una por cada asignatura seleccionada, que representa un posible horario completo para un alumno.

**Conflicto:**
Solapamiento horario entre dos secciones. Dos secciones están en conflicto si comparten al menos un bloque de tiempo.

**Estructura de Horario:**
Patrón único de horario representado por un bitset. Múltiples secciones pueden compartir la misma estructura (mismo horario, diferente asignatura/profesor).

**Estrategia de Optimización:**
Algoritmo que asigna un score a cada horario según un criterio específico (ej: minimizar ventanas, horario temprano).

**ETL (Extract, Transform, Load):**
Proceso de extracción de datos desde Excel, transformación/normalización, y carga en tabla staging.

**Horario (bloque):**
Período específico de tiempo en un día de la semana (ej: Lunes 08:00-10:00 en Sala 301).

**Jornada:**
Modalidad horaria: diurno, vespertino, online.

**Plan de Estudio:**
Definición formal de asignaturas, requisitos y secuencia de un programa. Una carrera puede tener múltiples planes (por año de ingreso).

**Poda:**
Técnica de optimización que descarta ramas del espacio de búsqueda que no pueden producir soluciones óptimas.

**Repository:**
Patrón de diseño que abstrae el acceso a datos, centralizando queries y lógica de persistencia.

**Requisito (prerrequisito):**
Asignatura que debe estar aprobada antes de poder cursar otra asignatura.

**Score:**
Puntuación numérica (0-100) que indica la calidad de un horario según un criterio específico.

**Sección:**
Instancia específica de una asignatura en un período, con horario y profesor asignados. Una asignatura puede tener múltiples secciones.

**Sede:**
Campus o ubicación física de la institución. Alumnos y profesores pertenecen a una sede específica.

**Service:**
Patrón de diseño que encapsula lógica de negocio compleja, orquestando operaciones entre múltiples repositories.

**Staging (tabla):**
Tabla temporal que almacena datos crudos del Excel antes de ser procesados y normalizados en las tablas definitivas.

**Strategy Pattern:**
Patrón de diseño que encapsula algoritmos intercambiables en clases separadas, permitiendo selección en tiempo de ejecución.

**TTL (Time To Live):**
Tiempo de vida de un dato en caché antes de ser considerado obsoleto y requerir actualización.

**Ventana:**
Tiempo libre entre dos clases consecutivas en un mismo día. Las ventanas largas son generalmente indeseables.

---

## Referencias y Recursos

### Documentación Técnica

**Django:**
- Documentación oficial: https://docs.djangoproject.com/
- Django ORM: https://docs.djangoproject.com/en/4.2/topics/db/
- Django REST Framework: https://www.django-rest-framework.org/

**Patrones de Diseño:**
- "Design Patterns: Elements of Reusable Object-Oriented Software" - Gang of Four
- "Patterns of Enterprise Application Architecture" - Martin Fowler (Repository Pattern)
- Refactoring Guru: https://refactoring.guru/design-patterns

**Performance:**
- Django Database Optimization: https://docs.djangoproject.com/en/4.2/topics/db/optimization/
- Redis Documentation: https://redis.io/documentation

### Libros Recomendados

**Arquitectura:**
- "Clean Architecture" - Robert C. Martin
- "Domain-Driven Design" - Eric Evans

**Python/Django:**
- "Two Scoops of Django" - Daniel Roy Greenfeld
- "Test-Driven Development with Python" - Harry J.W. Percival

### Herramientas de Desarrollo

**IDEs:**
- PyCharm Professional (gratis para estudiantes)
- VS Code con extensiones: Python, Django, REST Client

**Testing:**
- pytest: https://docs.pytest.org/
- coverage.py: https://coverage.readthedocs.io/

**Profiling:**
- Django Debug Toolbar: https://django-debug-toolbar.readthedocs.io/
- py-spy: https://github.com/benfred/py-spy

**Deployment:**
- Docker: https://www.docker.com/
- Gunicorn: https://gunicorn.org/
- Nginx: https://nginx.org/

---

## Apéndices

### Apéndice A: Comandos Útiles

**Desarrollo:**
```bash
# Iniciar servidor de desarrollo
python manage.py runserver

# Ejecutar tests
pytest

# Ejecutar tests con cobertura
pytest --cov=apps --cov-report=html

# Cargar datos desde Excel
python manage.py cargar_excel datos/oferta.xlsx --periodo 2025-2

# Limpiar staging antes de cargar
python manage.py cargar_excel datos/ --limpiar-staging

# Crear superusuario
python manage.py createsuperuser

# Shell interactivo
python manage.py shell
```

**Base de datos:**
```bash
# Crear migraciones
python manage.py makemigrations

# Aplicar migraciones
python manage.py migrate

# Verificar estado de migraciones
python manage.py showmigrations

# SQL de una migración
python manage.py sqlmigrate app_name 0001
```

**Producción:**
```bash
# Recolectar archivos estáticos
python manage.py collectstatic --noinput

# Verificar deployment checklist
python manage.py check --deploy

# Iniciar Gunicorn
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

### Apéndice B: Estructura de Respuestas API

**Generación de horarios exitosa:**
```json
{
  "success": true,
  "total_encontrados": 42,
  "horarios": [
    {
      "secciones": [
        {
          "id": 123,
          "asignatura": "CÁLCULO I",
          "codigo": "MAT101-A",
          "profesor": "JUAN PÉREZ",
          "horarios": [
            {
              "dia": "lunes",
              "inicio": "08:00",
              "fin": "10:00",
              "sala": "A-301"
            }
          ]
        }
      ],
      "metricas": {
        "score": 92.5,
        "ventanas_minutos": 60,
        "dias_usados": 4,
        "hora_inicio_promedio": "08:30",
        "hora_fin_promedio": "17:00"
      }
    }
  ]
}
```

**Error de validación:**
```json
{
  "success": false,
  "error": "El alumno 12345 no cumple los requisitos para Cálculo II",
  "detalles": {
    "asignatura": "Cálculo II",
    "requisitos_faltantes": ["Cálculo I", "Álgebra Lineal"]
  }
}
```

**Sin horarios posibles:**
```json
{
  "success": false,
  "message": "No se encontraron horarios sin conflictos",
  "sugerencias": [
    "Intenta con menos asignaturas simultáneas",
    "Algunas asignaturas solo tienen secciones en horarios conflictivos"
  ],
  "horarios": []
}
```

### Apéndice C: Ejemplo de Configuración Nginx

```nginx
server {
    listen 80;
    server_name api.horarios.example.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.horarios.example.com;

    ssl_certificate /etc/letsencrypt/live/api.horarios.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.horarios.example.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 30s;
    }

    location /static/ {
        alias /var/www/horarios/static/;
    }

    location /media/ {
        alias /var/www/horarios/media/;
    }
}
```

---

## Control de Versiones

**Versión:** 2.0
**Fecha:** Diciembre 2024
**Autor:** Desarrollador del Proyecto
**Cambios principales:**
- Incorporación del sistema ETL completo
- Actualización de BaseRepository con mejoras identificadas
- Refinamiento de fases de implementación
- Expansión de documentación técnica

**Versión anterior:** 1.0 (Plan inicial sin ETL detallado)

---

**Fin del documento**