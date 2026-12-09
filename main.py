import os
import sys
import glob
import logging
import argparse
import src.config as config
from datetime import date
from src.clean_engine import clean_dataframes, clean_up_columns
from src.extract_from_sources import extract_all_sources
from src.transform_base_dims import transform_base_dimensions
from src.transform_conf_dims import transform_conformed_dimensions
from src.transform_fact_tabl import transform_fact_tables
from src.audit_homologation_tables import audit_homologation_tables, check_referential_integrity
from src.load_to_parquet import load_all_to_parquet, clear_parquets
from src.logs_manager import _clear_logs
from src.run_report import report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
report.attach_log_counter()   # después de basicConfig

def get_latest_file(pattern_path: str) -> list[str]:
    """
    Busca los archivos que coinciden con el patrón especificado
    y retorna una lista con el más reciente por fecha de modificación
    (lista vacía si no hay coincidencias, igual que get_all_files).
    """
    matching_files = glob.glob(pattern_path)
    if not matching_files:
        logging.warning(f"⚠️ No se encontraron archivos con el patrón: '{pattern_path}'")
        return []

    latest_file = max(matching_files, key=os.path.getmtime)
    logging.info(f"🔎 Archivo detectado más reciente: {latest_file}")
    return [latest_file]

def get_all_files(pattern_path: str) -> list[str]:
    matching_files = glob.glob(pattern_path)
    if not matching_files:
        logging.warning(f"⚠️ No se encontraron archivos con el patrón: '{pattern_path}'")
        return []
    
    matching_files.sort(key=os.path.getmtime)
    logging.info(f"🔎 Archivos {pattern_path} detectados para procesar: {len(matching_files)}")
    return matching_files

def load_input_sources(config_path: str) -> dict[str, list[str]]:
    """
    Carga la configuración de fuentes desde un archivo TXT separado por '|'.
    """
    if not os.path.exists(config_path):
        sys.exit(f"❌ No se encontró el archivo de configuración: {config_path}")

    input_sources: dict[str, list[str]] = {}

    with open(config_path, "r", encoding="utf-8-sig") as file:

        # Read column names
        headers = [value.strip() for value in file.readline().split("|")]

        for line in file:
            if not line.strip():
                continue

            # Read values and remove surrounding spaces
            values = [value.strip() for value in line.split("|")]
            row = dict(zip(headers, values))

            key = row["key"]
            folder = row["folder"].replace("{OUTPUT_DIR}", config.OUTPUT_DIR)
            pattern = row["filename_pattern"]

            # last: el más reciente que coincide con el patrón.
            # all y unique: todos los que coinciden (unique es un nombre exacto: a lo sumo uno).
            mode = row.get("mode", "").lower()

            full_pattern = os.path.normpath(os.path.join(folder, pattern))

            if mode == "last":
                input_sources[key] = get_latest_file(full_pattern)
            else:   # all y unique
                input_sources[key] = get_all_files(full_pattern)

    return input_sources

def run_proyect_pipeline(input_sources):
    try:
        raw_data = extract_all_sources(input_sources)
        clean_data = clean_dataframes(raw_data)
        load_all_to_parquet(clean_data, config.OUTPUT_DIR)
    except Exception as e:
        logging.critical(f"💥 Error crítico en el pipeline: {e}", exc_info=True)
 
def run_block(name, func, *args):
    """Ejecuta un bloque del pipeline. Ante un error no programado registra dónde ocurrió y corta la corrida."""
    try:
        return func(*args)
    except Exception as e:
        report.stop(name, e)
        raise

def run_pipeline(input_sources, year=None):
    try:
        logging.info("🚀 === INICIANDO PIPELINE ETL ===")
        data_mart = {} #Shopping cart to check_out
        raw_data = run_block("Extract", extract_all_sources, input_sources)
        clean_data = run_block("Clean", clean_dataframes, raw_data)
        base_dims = run_block("Base", transform_base_dimensions, clean_data)
        data_mart = data_mart | base_dims
        conformed_dims = run_block("Conformed", transform_conformed_dimensions, clean_data, data_mart)
        data_mart = data_mart | conformed_dims
        audit_homologation_tables(clean_data,data_mart)
        fact_tables = run_block("Facts", transform_fact_tables, clean_data, data_mart, year)
        data_mart = data_mart | fact_tables
        data_mart = clean_up_columns(data_mart)
        check_referential_integrity(data_mart)

        # Agregar los datos de DEBUG
        #data_mart = data_mart | clean_data

        # Export Shopping cart contents
        clear_parquets(config.OUTPUT_DIR)
        run_block("Load", load_all_to_parquet, data_mart, config.OUTPUT_DIR)

    except Exception as e:
        report.stop("Pipeline", e)   # solo cuenta si el corte no ocurrió dentro de un bloque
        logging.critical(f"💥 Corrida detenida: {e}", exc_info=True)
    finally:
        report.summary()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Parametros del ejecutable del pipeline")
    parser.add_argument(
        "-f", "--full", 
        action="store_true", 
        help="Activa la exportacion de proyectos"
    )
    parser.add_argument("-y", "--year", type=int, default=date.today().year,
                        help="Año que procesa FactBolsaDeHoras (por defecto, el año actual)")
    args = parser.parse_args()
    # NO se borra el log con  --help o un parametro roto
    _clear_logs()    

    config_csv = os.path.join(config.CONFIG_DIR, "input_sources.txt")
    config_csv_extra = os.path.join(config.CONFIG_DIR, "extra_sources.txt")
    input_sources = load_input_sources(config_csv)   
    if args.full:
        input_sources_extra = load_input_sources(config_csv_extra)   
        input_sources = input_sources | input_sources_extra
        proy = {"archivoproyect": input_sources.pop("archivoproyect")}
        run_proyect_pipeline(proy)
    run_pipeline(input_sources, args.year)