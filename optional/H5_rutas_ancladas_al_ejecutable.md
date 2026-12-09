# H5 (opcional): rutas ancladas a la carpeta del ejecutable

**No está aplicado en el paquete.** Depende de cómo Nuitka (modo onefile) informa la ubicación del ejecutable
y no se pudo probar en el entorno de revisión (no tiene Nuitka). Aplicarlo solo después de la prueba de abajo.

## Qué resuelve
Hoy `main.cfg`, `config/`, `data/raw`, la carpeta de auditoría y `OUTPUT_DIR` son relativos al directorio desde el
que se lanza el programa. Si se lanza desde otra carpeta (acceso directo, tarea programada) se detiene con un mensaje
claro, pero el criterio del dueño es que el ejecutable sea la raíz de todas las rutas.

## Cambios propuestos

`src/config.py` (al inicio del módulo):

```python
import sys
from pathlib import Path

def carpeta_base() -> Path:
    # compilado con Nuitka: carpeta del ejecutable; en desarrollo: carpeta del proyecto
    if "__compiled__" in globals():
        return Path(sys.argv[0]).resolve().parent
    return Path(__file__).resolve().parent.parent

BASE_DIR = carpeta_base()

def _ruta(valor):
    p = Path(valor)
    return str(p if p.is_absolute() else BASE_DIR / p)
```

y leer `main.cfg` desde `BASE_DIR`, pasando las tres rutas por `_ruta`:

```python
LOGS_DIR, CONFIG_DIR, OUTPUT_DIR = (_ruta(r) for r in cargar_configuracion(str(BASE_DIR / "main.cfg")))
```

`main.py`, en `load_input_sources`, anclar también la columna `folder` de los archivos de fuentes:

```python
folder = row["folder"].replace("{OUTPUT_DIR}", config.OUTPUT_DIR)
if not os.path.isabs(folder):
    folder = os.path.join(config.BASE_DIR, folder)
```

## Prueba previa obligatoria (en la máquina con Nuitka)
1. Compilar una versión de prueba con `compile.bat` que imprima `sys.argv[0]` y `__compiled__.containing_dir`.
2. Ejecutarla en modo onefile desde otro directorio (por ejemplo, `cd C:\` y llamarla con su ruta completa).
3. Confirmar que `sys.argv[0]` apunta al ejecutable original y no a la carpeta temporal de extracción. Si no,
   usar `__compiled__.containing_dir` en `carpeta_base()`.

## Tests
Los tests de `tests/` usan rutas relativas al directorio temporal de cada prueba. Con las rutas ancladas hay que
ajustarlos (por ejemplo, reemplazando `config.BASE_DIR` por la carpeta temporal con `mock.patch.object`).
Agregar un test que ejecute con otro directorio de trabajo y compruebe que encuentra `main.cfg`.

## Documentación
`Modelo Modulos.md` (config.py y la nota sobre rutas relativas al directorio de ejecución) y `README.md` (sección Configuración).
