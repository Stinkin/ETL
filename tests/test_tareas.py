"""Tareas y asignación de recursos: la tarea se identifica por nombre + proyecto (ver Modelo ETL.md)."""
import _setup
import os
import unittest
from unittest import mock

import pandas as pd

import src.transform_fact_tabl as tf
from src.transform_conf_dims import _build_dim_tarea
from src.transform_fact_tabl import _build_fact_asignacion_recursos


def leer(ruta):
    with open(ruta, "rb") as f:
        return f.read().decode("utf-8-sig")


class TestDimTarea(_setup.InTempDir):

    def entradas(self, plan):
        clean = {
            "MapeoTareas": pd.DataFrame({
                "Tarea": ["Implementación", "Implementación", "Diseño"],
                "KeyTareaClasificacion": [1, 1, 1],
                "KeyProyecto": ["P1", "P2", "P1"]}),
            "RegistroPlanificacion": plan,
        }
        dims = {
            "DimProyecto": pd.DataFrame({"KeyProyecto": ["0", "P1", "P2"], "Cod Proy.": ["0", "P1", "P2"],
                                         "NombreProyecto": ["Sin Proyecto", "Uno", "Dos"]}),
            "DimTareaClasificacion": pd.DataFrame({"KeyTareaClasificacion": [0, 1]}),
        }
        return clean, dims

    def test_la_misma_tarea_en_otro_proyecto_no_catalogado_se_agrega_sin_clasificar_y_se_informa(self):
        plan = pd.DataFrame({"Tarea": ["Implementación", "Diseño"], "Cod Proy.": ["P1", "P2"], "Proyecto": ["Uno", "Dos"]})
        dim = _build_dim_tarea(*self.entradas(plan))
        self.assertEqual(len(dim), 4)                     # 3 del catálogo + (Diseño, P2)
        nuevas = dim[dim["KeyTareaClasificacion"] == 0]
        self.assertEqual(list(zip(nuevas["NombreTarea"], nuevas["KeyProyecto"])), [("Diseño", "P2")])
        self.assertIn("Tarea no catalogada (agregada sin clasificar): 'Diseño' | Proyecto: 'Dos' (P2)",
                      leer(os.path.join("logs", "DimTarea_Error.txt")))
        self.assertTrue(os.path.exists(os.path.join("logs", "DimTarea_Faltantes.csv")))

    def test_si_todo_esta_catalogado_no_agrega_ni_informa(self):
        plan = pd.DataFrame({"Tarea": ["Implementación", "Implementación", "Diseño"],
                             "Cod Proy.": ["P1", "P2", "P1"], "Proyecto": ["Uno", "Dos", "Uno"]})
        dim = _build_dim_tarea(*self.entradas(plan))
        self.assertEqual(len(dim), 3)
        self.assertFalse(os.path.exists(os.path.join("logs", "DimTarea_Faltantes.csv")))


class TestFactAsignacion(_setup.InTempDir):

    def construir(self, filas):
        plan = pd.DataFrame(filas, columns=["Tarea", "Proyecto", "Minutos"])
        plan["Fecha"] = "01/05/2026"
        plan["Equipo"] = "EQ"
        plan["Responsable"] = "Ana"
        clean = {
            "RegistroPlanificacion": plan,
            "HomologacionEquipo": pd.DataFrame({"EquipoOrigen": ["EQ"], "EquipoHomologado": ["Equipo A"]}),
            "HomologacionRecurso": pd.DataFrame({"NombreRecurso": ["Ana"], "EquipoHomologado": ["Equipo A"], "KeyRecurso": [7]}),
        }
        dims = {
            "DimTarea": pd.DataFrame({"KeyTarea": [10, 20], "NombreTarea": ["Implementación", "Implementación"],
                                      "KeyProyecto": ["P1", "P2"]}),
            "DimProyecto": pd.DataFrame({"KeyProyecto": ["0", "P1", "P2"],
                                         "NombreProyecto": ["Sin Proyecto", "Uno", "Dos"]}),
        }
        return _build_fact_asignacion_recursos(clean, dims)

    def test_la_tarea_se_resuelve_por_nombre_y_proyecto(self):
        hecho = self.construir([("Implementación", "Uno", 60), ("Implementación", "Dos", 120)])
        pares = {(r.KeyProyecto, int(r.KeyTarea)) for r in hecho.itertuples()}
        self.assertEqual(pares, {("P1", 10), ("P2", 20)})

    def test_tarea_o_proyecto_sin_resolver_se_cargan_con_clave_0_y_se_informan_como_error(self):
        hecho = self.construir([("Implementación", "Uno", 60), ("Implementación", "Fantasma", 30), ("Diseño", "Uno", 30)])
        self.assertEqual(len(hecho), 3)                                   # las filas se cargan igualmente
        self.assertEqual(int((hecho["KeyTarea"].astype(int) == 0).sum()), 2)
        self.assertEqual(round(float(hecho["HorasAsignadas"].sum()), 2), 2.0)   # las horas no se pierden
        errores = leer(os.path.join("logs", "FactAsignacionRecursos_Error.txt"))
        self.assertIn("Error de integridad. Proyecto no encontrado en DimProyecto: 'Fantasma'", errores)
        self.assertIn("Error de integridad. Tarea no catalogada: 'Diseño' | Proyecto: 'Uno'", errores)

    def test_proyecto_vacio_se_informa_como_vacio(self):
        self.construir([("Implementación", "", 60)])
        self.assertIn("Proyecto no encontrado en DimProyecto: '(vacío)'",
                      leer(os.path.join("logs", "FactAsignacionRecursos_Error.txt")))


class TestAnioDeProceso(_setup.Base):

    def probar(self, year):
        vistos = {}

        def bolsa(clean_data, dimensions, year=None):
            vistos["year"] = year
            return pd.DataFrame({"a": [1]})

        with mock.patch.dict(tf.FACT_BUILDERS, {"FactBolsaDeHoras": bolsa}, clear=True):
            tf.transform_fact_tables({}, {}, year)
        return vistos["year"]

    def test_el_anio_llega_solo_al_constructor_de_la_bolsa(self):
        self.assertEqual(self.probar(2025), 2025)

    def test_sin_parametro_el_constructor_decide_el_anio_actual(self):
        self.assertIsNone(self.probar(None))


if __name__ == "__main__":
    unittest.main()
