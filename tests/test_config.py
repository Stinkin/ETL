"""Lectura y validación de main.cfg (src/config.py)."""
import _setup
import unittest

from src.config import cargar_configuracion


class TestConfig(_setup.InTempDir):

    def escribir(self, texto):
        ruta = self.tmp / "main.cfg"
        ruta.write_text(texto, encoding="utf-8")
        return str(ruta)

    def test_lee_las_tres_claves_con_o_sin_comillas_y_comentarios(self):
        ruta = self.escribir('# comentario\nLOGS_DIR = "logs"\nCONFIG_DIR = config\n\nOUTPUT_DIR = \'data/processed\'\n')
        self.assertEqual(cargar_configuracion(ruta), ("logs", "config", "data/processed"))

    def test_archivo_ausente_detiene_con_mensaje(self):
        with self.assertRaises(FileNotFoundError):
            cargar_configuracion(str(self.tmp / "no_existe.cfg"))

    def test_clave_ausente_o_mal_escrita_detiene(self):
        ruta = self.escribir("LOG_DIR = logs\nCONFIG_DIR = config\nOUTPUT_DIR = salida\n")   # LOG_DIR en vez de LOGS_DIR
        with self.assertRaises(KeyError):
            cargar_configuracion(ruta)

    def test_valor_vacio_detiene(self):
        ruta = self.escribir("LOGS_DIR =\nCONFIG_DIR = config\nOUTPUT_DIR = salida\n")
        with self.assertRaises(ValueError):
            cargar_configuracion(ruta)


if __name__ == "__main__":
    unittest.main()
