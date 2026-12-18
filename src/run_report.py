"""Resumen de la corrida: cada bloque informa cuántos elementos procesó (N/M)."""
import logging
from pathlib import Path

import src.config as config

BLOCK_ORDER = ["Extract", "Clean", "Base", "Conformed", "Facts", "Load"]
UNIDADES = {"Extract": "archivos"}


class _LogCounter(logging.Handler):
    """Cuenta las advertencias y los errores registrados durante la corrida."""

    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.warnings = 0
        self.errors = 0

    def emit(self, record):
        if record.levelno >= logging.ERROR:
            self.errors += 1
        else:
            self.warnings += 1


class RunReport:
    def __init__(self):
        self._counter = _LogCounter()
        self.reset()

    def reset(self):
        self.blocks = {}      # bloque -> {"ok": [items], "skipped": {item: motivo}, "failed": {item: motivo}}
        self.stopped = None   # (bloque, detalle) del primer corte
        self._counter.warnings = 0
        self._counter.errors = 0

    def attach_log_counter(self):
        """Llamar DESPUÉS de logging.basicConfig (si no, basicConfig queda sin efecto)."""
        logging.getLogger().addHandler(self._counter)

    def _block(self, block):
        return self.blocks.setdefault(block, {"ok": [], "skipped": {}, "failed": {}})

    def ok(self, block, item):
        self._block(block)["ok"].append(item)

    def skip(self, block, item, reason):
        """Elemento omitido por una advertencia programada (fuente faltante, resultado vacío)."""
        self._block(block)["skipped"][item] = reason

    def fail(self, block, item, reason):
        """Elemento que falló sin cortar la corrida (por ejemplo, una escritura)."""
        self._block(block)["failed"][item] = reason

    def stop(self, block, error):
        """Registra dónde se cortó la corrida. Solo se conserva el primer corte."""
        if self.stopped is None:
            if isinstance(error, KeyError) and error.args:
                detalle = f"falta '{error.args[0]}' (¿fuente faltante o columna ausente?)"
            else:
                detalle = str(error)
            self.stopped = (block, detalle)

    @staticmethod
    def _hallazgos_de_auditoria():
        carpeta = Path(config.LOGS_DIR)
        hallazgos = []
        if not carpeta.exists():
            return hallazgos
        for f in sorted(carpeta.glob("*_Error.txt")):
            lineas = f.read_text(encoding="utf-8", errors="replace").splitlines()
            hallazgos.append((f.name, sum(1 for linea in lineas if linea.startswith("- ")), "registros"))
        for f in sorted(carpeta.glob("*_Faltantes.csv")):
            lineas = f.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            hallazgos.append((f.name, max(len(lineas) - 1, 0), "filas"))
        return hallazgos

    def summary(self, order=BLOCK_ORDER):
        lineas = ["", "=" * 20 + " RESUMEN DE LA CORRIDA " + "=" * 20]
        detalle = []
        observaciones = False
        for bloque in order:
            datos = self.blocks.get(bloque)
            if self.stopped and self.stopped[0] == bloque:
                estado = "DETENIDO"
            elif datos is None:
                estado = "NO EJECUTADO"
            elif datos["failed"]:
                estado = "CON ERRORES"
            elif datos["skipped"]:
                estado = "CON OMITIDAS"
            else:
                estado = "OK"
            if datos:
                n = len(datos["ok"])
                m = n + len(datos["skipped"]) + len(datos["failed"])
                conteo = f"{n}/{m} {UNIDADES.get(bloque, 'tablas')}"
                for item, motivo in datos["skipped"].items():
                    detalle.append(f"  - [{bloque}] omitida: {item} ({motivo})")
                for item, motivo in datos["failed"].items():
                    detalle.append(f"  - [{bloque}] error: {item} ({motivo})")
                observaciones = observaciones or bool(datos["skipped"] or datos["failed"])
            else:
                conteo = "-"
            lineas.append(f"{bloque:<10} {estado:<13} {conteo}")

        lineas += detalle
        hallazgos = self._hallazgos_de_auditoria()
        if hallazgos:
            lineas.append("Archivos de auditoría con hallazgos:")
            lineas += [f"  - {nombre} ({cantidad} {unidad})" for nombre, cantidad, unidad in hallazgos]
        lineas.append(f"Advertencias: {self._counter.warnings} | Errores: {self._counter.errors}")

        if self.stopped:
            bloque, motivo = self.stopped
            lineas.append(f"⛔ Corrida detenida en [{bloque}]: {motivo}")
            if bloque == "Load":
                lineas.append("   La carga quedó incompleta: revisar la carpeta de salida.")
            else:
                lineas.append("   Se cortó para que se corrija; los parquet anteriores quedan intactos.")
        elif observaciones or hallazgos or self._counter.errors:
            lineas.append("⚠️  Corrida completa con observaciones: revisar lo anterior.")
        else:
            lineas.append("✅  Corrida completa, sin observaciones.")
        lineas.append("=" * 63)
        logging.info("\n".join(lineas))


report = RunReport()
