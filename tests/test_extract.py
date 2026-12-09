"""Fuentes de archivos: lista de archivos, fuentes faltantes, archivos dañados y formato del Kairos."""
import _setup
import os
import unittest
from unittest import mock

import pandas as pd

import main
import src.config as config
from src.extract_from_sources import adjust_registro_horas, extract_all_sources, read_single_file
from src.run_report import report

ENCABEZADO = "key | folder | filename_pattern | mode\n"


class TestListaDeArchivos(_setup.InTempDir):

    def setUp(self):
        super().setUp()
        os.makedirs("data/raw")

    def archivo(self, nombre, mtime=None, contenido="a,b\n1,2\n"):
        ruta = os.path.join("data", "raw", nombre)
        with open(ruta, "w") as f:
            f.write(contenido)
        if mtime:
            os.utime(ruta, (mtime, mtime))
        return ruta

    def test_get_latest_file_devuelve_una_lista_con_el_mas_reciente(self):
        self.archivo("r_viejo.csv", mtime=1_000_000)
        nuevo = self.archivo("r_nuevo.csv", mtime=2_000_000)
        self.assertEqual(main.get_latest_file(os.path.join("data", "raw", "r_*.csv")), [nuevo])

    def test_get_latest_file_sin_coincidencias_devuelve_lista_vacia(self):
        self.assertEqual(main.get_latest_file(os.path.join("data", "raw", "nada_*.csv")), [])

    def test_fuentes_sin_archivos_quedan_con_lista_vacia_en_los_tres_modos(self):
        self.archivo("real.csv")
        cfg = os.path.join(self.tmp, "cfg.txt")
        with open(cfg, "w") as f:
            f.write(ENCABEZADO
                    + "ultimo | data/raw | Falta_*.xlsx | LAST\n"
                    + "unico | data/raw | Falta.xlsx | UNIQUE\n"
                    + "todos | data/raw | Falta_*.csv | ALL\n"
                    + "real | data/raw | real.csv | UNIQUE\n")
        fuentes = main.load_input_sources(cfg)
        self.assertEqual((fuentes["ultimo"], fuentes["unico"], fuentes["todos"]), ([], [], []))
        self.assertEqual(fuentes["real"], [os.path.join("data", "raw", "real.csv")])

    def test_la_extraccion_sigue_cuando_una_fuente_no_tiene_archivos(self):
        real = self.archivo("real.csv")
        resultado = extract_all_sources({"real": [real], "ultimo": []})
        self.assertIn("real", resultado)
        self.assertEqual(report.blocks["Extract"]["ok"], ["real.csv"])

    def test_marcador_output_dir_se_reemplaza_por_la_carpeta_de_salida(self):
        os.makedirs("salida")
        with open(os.path.join("salida", "bajada.parquet"), "w") as f:
            f.write("x")
        cfg = os.path.join(self.tmp, "cfg.txt")
        with open(cfg, "w") as f:
            f.write(ENCABEZADO + "bajada | {OUTPUT_DIR} | bajada.parquet | UNIQUE\n")
        with mock.patch.object(config, "OUTPUT_DIR", "salida"):
            fuentes = main.load_input_sources(cfg)
        self.assertEqual(fuentes["bajada"], [os.path.join("salida", "bajada.parquet")])


class TestArchivoIlegible(_setup.InTempDir):

    def test_archivo_inexistente_devuelve_vacio_con_advertencia(self):
        self.assertEqual(read_single_file("no_existe.xlsx", "x"), {})

    def test_archivo_que_existe_pero_no_se_puede_leer_corta_la_corrida(self):
        with open("malo.xlsx", "wb") as f:
            f.write(b"esto no es un xlsx")
        with self.assertRaises(RuntimeError) as ctx:
            read_single_file("malo.xlsx", "x")
        self.assertIn("malo.xlsx", str(ctx.exception))


def kairos(filas=3, pie=False):
    df = pd.DataFrame({
        "Periodo (Día)": pd.to_datetime(["2026-01-01"] * filas),
        "Nombre y Apellido": ["Ana"] * filas,
        "Requerimiento": ["Req"] * filas,
        "SDREQ": ["SD1"] * filas,
        "Horas Cargadas": [8.0] * filas,
        "Gerencia": ["G"] * filas,
        "Equipo": ["E"] * filas,
    })
    if pie:   # el pie conserva el tipo fecha de la columna (el texto TOTAL HORAS va en otra columna)
        fila = pd.DataFrame({
            "Periodo (Día)": pd.to_datetime([None]),
            "Nombre y Apellido": ["TOTAL HORAS"],
            "Requerimiento": [None],
            "SDREQ": [None],
            "Horas Cargadas": [24.0],
            "Gerencia": [None],
            "Equipo": [None],
        })
        df = pd.concat([df, fila], ignore_index=True)
    return df


class TestFormatoKairos(_setup.Base):

    def test_descarta_el_pie_solo_si_dice_total_horas(self):
        self.assertEqual(len(adjust_registro_horas(kairos(3, pie=True))), 3)

    def test_sin_pie_conserva_todas_las_filas(self):
        salida = adjust_registro_horas(kairos(3))
        self.assertEqual(len(salida), 3)
        self.assertEqual(list(salida["ID"]), [1, 2, 3])

    def test_falta_una_columna_requerida_corta_con_mensaje(self):
        with self.assertRaises(ValueError) as ctx:
            adjust_registro_horas(kairos().drop(columns=["SDREQ"]))
        self.assertIn("SDREQ", str(ctx.exception))

    def test_periodo_como_texto_corta_con_mensaje(self):
        df = kairos()
        df["Periodo (Día)"] = df["Periodo (Día)"].dt.strftime("%d/%m/%Y")
        with self.assertRaises(ValueError):
            adjust_registro_horas(df)


if __name__ == "__main__":
    unittest.main()
