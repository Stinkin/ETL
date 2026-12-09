# ETL: archivos a Data Pond (Parquet)

Procesa los archivos fuente (Excel, CSV, Parquet y MS Project) y genera dimensiones y tablas de hechos en formato Parquet. Esos archivos son la fuente de los reportes de Power BI.

## Requisitos

- Python con las librerías de `requirements.txt`: `pip install -r requirements.txt` (pandas 3.0 o superior).
- Windows y MS Project solo para el modo `-f` (lectura de archivos `.mpp`, ver más abajo).

## Configuración

- `main.cfg` define las rutas del programa: `LOGS_DIR` (auditoría, por defecto `logs`), `CONFIG_DIR` (por defecto `config`) y `OUTPUT_DIR` (salida de los parquet). Las tres son obligatorias: si falta el archivo, una clave o un valor, el programa se detiene con un mensaje claro.
- Las rutas son relativas al directorio de ejecución: hay que ejecutar el programa desde la carpeta del proyecto (o, si está compilado, desde la carpeta que contiene `main.cfg` y `config/`).
- Hay un perfil de desarrollo (`main - TEST.cfg`) y uno de producción (`main - PROD.cfg`); el programa siempre lee `main.cfg`.
- En `config/input_sources.txt`, el número que aparece en algunos patrones (por ejemplo `DTI 2026 - *.xlsx`) es la versión del archivo, no el año calendario.

## Cómo ejecutarlo

```
python main.py            ejecución normal
python main.py -y 2025    FactBolsaDeHoras procesa el año 2025 (por defecto, el año actual)
python main.py -f         además, el paso de proyectos con las fuentes de config/extra_sources.txt
python main.py -h         ayuda
```

El modo `-f` (archivos `.mpp`) forma parte del circuito pero todavía no está implementado por completo: hoy se usa la solución alternativa que genera el Excel `Recursos - Planificacion`. No se usa en producción.

1. Limpia los archivos de auditoría de la carpeta `LOGS_DIR`.
2. Lee las fuentes de `config/input_sources.txt`, limpia, construye dimensiones y hechos.
3. Justo antes de escribir, borra los `.parquet` anteriores de `OUTPUT_DIR` (conserva `bajadaproyectos.parquet`) y escribe los nuevos.

Un archivo fuente que no existe es una advertencia y la corrida continúa. Un archivo que existe pero no se puede leer, o cualquier error no programado, corta la corrida para que se corrija. Si algún parquet está abierto en Power BI, la corrida se detiene y lo indica: cerrarlo y volver a ejecutar.

## Cómo saber si salió bien

- La consola termina con el resumen de la corrida: una línea por bloque (Extract, Clean, Base, Conformed, Facts y Load) con los elementos procesados sobre los esperados (N/M), lo omitido y su causa, los archivos de auditoría con hallazgos y el conteo de advertencias y errores.
- La última línea dice una de tres cosas: `Corrida completa, sin observaciones`, `Corrida completa con observaciones` (hay que leer lo anterior) o `Corrida detenida en [bloque]` (la corrida se cortó para que se corrija).
- Revisar la carpeta de auditoría: los archivos `*_Error.txt` y `*_Faltantes.csv` listan lo que requiere corrección manual (los `*_OK.txt` indican que no hubo desvíos).
- Los parquet anteriores se borran recién al llegar a la carga. Si la corrida se detuvo antes, los parquet de `OUTPUT_DIR` son los de la corrida anterior.

## Estructura

| Carpeta / archivo | Contenido |
| ----------------- | --------- |
| `main.py` | Punto de entrada y orquestación |
| `main.cfg` | Rutas del programa (perfiles `main - TEST.cfg` y `main - PROD.cfg`) |
| `src/` | Extracción, limpieza, transformaciones, auditoría y carga |
| `config/input_sources.txt` | Fuentes de la ejecución normal (`key|folder|filename_pattern|mode`; mode: LAST, ALL o UNIQUE) |
| `config/extra_sources.txt` | Fuentes del paso de proyectos (`-f`); no se cargan en la ejecución normal |
| `data/raw/` | Archivos de origen |
| `data/processed/` | Parquet generados (`OUTPUT_DIR`; los consume Power BI) |
| `logs/` | Archivos de auditoría de la última corrida (`LOGS_DIR`) |
| `docs/` | Documentación del modelo |

## Tests

Desde la carpeta del proyecto (no necesita instalar nada, usa `unittest` de Python):

```
python -m unittest discover -s tests
```

Para ver el detalle de cada test, agregar `-v`. Con pytest también funcionan (`pytest tests`).

| Archivo | Qué verifica |
| ------- | ------------ |
| `tests/test_proyecto_rules.py` | Reglas de estado y situación de proyectos, horas, porcentaje, fechas y filtro "No" |
| `tests/test_tareas.py` | La tarea se identifica por nombre y proyecto (DimTarea y FactAsignacionRecursos), errores de integridad y año de proceso |
| `tests/test_extract.py` | Fuentes faltantes, archivos ilegibles, lista de archivos y formato del Kairos |
| `tests/test_run_report.py` | Resumen de la corrida: N/M por bloque, cortes y hallazgos de auditoría |
| `tests/test_integridad.py` | Control de integridad referencial previo a la carga |
| `tests/test_config.py` | Lectura y validación de `main.cfg` |
| `tests/test_clean_engine.py` | Higiene de datos (formato Título, nulos) y mayúsculas |
| `tests/test_fechas.py` | Conversión de fechas de Project y de Service Desk |
| `tests/test_load_to_parquet.py` | Limpieza previa de parquets y carga ante errores |
| `tests/test_guards.py` | Sin comparaciones con "NO"/"SI", sin años fijos, y documentación sincronizada con el código |

Los tests no tocan la carpeta real: trabajan en una carpeta temporal. Conviene correrlos antes de cambiar una regla y después de actualizar la documentación.

## Documentación

- `docs/Modelo Arquitectura.md`: principios del diseño.
- `docs/Modelo Dimensional.md`: tablas de dimensiones y hechos.
- `docs/Modelo ETL.md`: reglas de transformación de cada tabla.
- `docs/Modelo Modulos.md`: módulos, funciones y flujo de ejecución.

Regla del proyecto: si cambia una regla de negocio en el código, se actualiza `Modelo ETL.md` en el mismo cambio.
