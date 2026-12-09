"""Resumen de la corrida: N/M por bloque, cortes y hallazgos de auditoría (src/run_report.py)."""
import _setup
import unittest

import main
from src.run_report import report


def resumen(testcase):
    with testcase.assertLogs(level="INFO") as cm:
        report.summary()
    return "\n".join(r.getMessage() for r in cm.records)


class TestResumen(_setup.InTempDir):

    def test_corrida_completa_sin_observaciones(self):
        for bloque in ("Extract", "Clean", "Base", "Conformed", "Facts", "Load"):
            report.ok(bloque, "x")
        texto = resumen(self)
        self.assertIn("1/1 archivos", texto)
        self.assertIn("Corrida completa, sin observaciones", texto)

    def test_cuenta_n_sobre_m_y_lista_lo_omitido(self):
        report.ok("Extract", "a.xlsx")
        report.ok("Extract", "b.xlsx")
        report.skip("Extract", "c.xlsx", "no se extrajo ninguna tabla")
        texto = resumen(self)
        self.assertIn("2/3 archivos", texto)
        self.assertIn("CON OMITIDAS", texto)
        self.assertIn("omitida: c.xlsx", texto)
        self.assertIn("Corrida completa con observaciones", texto)

    def test_un_corte_marca_el_bloque_y_los_siguientes_no_se_ejecutaron(self):
        report.ok("Extract", "a.xlsx")
        report.stop("Clean", ValueError("archivo ilegible"))
        texto = resumen(self)
        self.assertIn("DETENIDO", texto)
        self.assertIn("NO EJECUTADO", texto)
        self.assertIn("Corrida detenida en [Clean]: archivo ilegible", texto)
        self.assertIn("los parquet anteriores quedan intactos", texto)

    def test_un_keyerror_dice_que_falta(self):
        report.stop("Facts", KeyError("DimProyectoEstado"))
        self.assertIn("falta 'DimProyectoEstado'", resumen(self))

    def test_solo_cuenta_el_primer_corte(self):
        report.stop("Extract", ValueError("primero"))
        report.stop("Pipeline", ValueError("segundo"))
        self.assertEqual(report.stopped, ("Extract", "primero"))

    def test_lista_los_archivos_de_auditoria_con_hallazgos(self):
        (self.tmp / "logs" / "DimX_Error.txt").write_text("TITULO\n- uno\n- dos\n", encoding="utf-8")
        (self.tmp / "logs" / "DimY_Faltantes.csv").write_text("a;b\n1;2\n3;4\n5;6\n", encoding="utf-8")
        texto = resumen(self)
        self.assertIn("DimX_Error.txt (2 registros)", texto)
        self.assertIn("DimY_Faltantes.csv (3 filas)", texto)

    def test_run_block_registra_el_bloque_y_vuelve_a_lanzar_el_error(self):
        def falla():
            raise ValueError("error no programado")
        with self.assertRaises(ValueError):
            main.run_block("Facts", falla)
        self.assertEqual(report.stopped, ("Facts", "error no programado"))


if __name__ == "__main__":
    unittest.main()
