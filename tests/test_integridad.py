"""Control de integridad referencial previo a la carga (audit_homologation_tables.py)."""
import _setup
import unittest

import pandas as pd

from src.audit_homologation_tables import SIN_DIMENSION_ESPERADO, check_referential_integrity


def tablas():
    return {
        "DimProyecto": pd.DataFrame({"KeyProyecto": ["P1", "P2"]}),
        "DimTarea": pd.DataFrame({"KeyTarea": [1, 2], "KeyProyecto": ["P1", "P2"]}),
        "FactX": pd.DataFrame({"KeyProyecto": ["P1", "P1"], "KeyTarea": [1, 2]}),
    }


class TestIntegridad(_setup.Base):

    def mensajes(self, data):
        with self.assertLogs(level="INFO") as cm:
            import logging
            logging.info("inicio")           # assertLogs exige al menos un mensaje
            check_referential_integrity(data)
        return [(r.levelname, r.getMessage()) for r in cm.records if r.getMessage() != "inicio"]

    def test_tablas_coherentes_no_informan_nada(self):
        self.assertEqual(self.mensajes(tablas()), [])

    def test_clave_sin_dimension_inesperada_es_error(self):
        data = tablas()
        data["FactX"] = pd.DataFrame({"KeyProyecto": ["P1", "P9"], "KeyTarea": [1, 2]})
        msgs = self.mensajes(data)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0][0], "ERROR")
        self.assertIn("[FactX.KeyProyecto]", msgs[0][1])

    def test_caso_esperado_se_informa_como_dato(self):
        self.assertIn(("FactSeguimientoProyectoAcumulado", "KeyProyecto"), SIN_DIMENSION_ESPERADO)
        data = tablas()
        data["FactSeguimientoProyectoAcumulado"] = pd.DataFrame({"KeyProyecto": ["P1", "HISTORICO"]})
        msgs = self.mensajes(data)
        self.assertEqual([m[0] for m in msgs], ["INFO"])
        self.assertIn("Esperado:", msgs[0][1])

    def test_no_compara_una_dimension_contra_si_misma(self):
        data = {"DimProyecto": pd.DataFrame({"KeyProyecto": ["P1"]})}
        self.assertEqual(self.mensajes(data), [])


if __name__ == "__main__":
    unittest.main()
