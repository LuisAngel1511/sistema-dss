import logging
import pandas as pd
from db.connection import get_engine_oltp, get_engine_dm
import etl.extract as extract
import etl.transform as transform
import etl.load as load

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    filename="etl_hechos.log",
    filemode="a"
)

def main():
    logging.info("Inicio ETL de HECHOS")

    engine_oltp = get_engine_oltp()
    engine_dm = get_engine_dm()

    # Cargar dimensiones necesarias desde el DM
    dim_cliente = pd.read_sql("SELECT * FROM dim_cliente", engine_dm)
    dim_usuario = pd.read_sql("SELECT * FROM dim_usuario", engine_dm)
    dim_fase = pd.read_sql("SELECT * FROM dim_fase", engine_dm)
    dim_severidad = pd.read_sql("SELECT * FROM dim_severidad_defecto", engine_dm)
    dim_tiempo = pd.read_sql("SELECT * FROM dim_tiempo", engine_dm)
    dim_proyecto = pd.read_sql("SELECT * FROM dim_proyecto", engine_dm)

    # === fact_ingresos ===
    df_facturacion = extract.obtener_facturacion(engine_oltp)
    df_proyectos = extract.obtener_proyectos(engine_oltp)
    fact_ingresos = transform.transformar_fact_ingresos(
        df_facturacion, df_proyectos, dim_cliente, dim_proyecto, dim_tiempo
    )
    load.cargar_fact_ingresos(engine_dm, fact_ingresos)
    logging.info("fact_ingresos cargada")

    # === fact_horas_proyecto ===
    df_horas = extract.obtener_registro_horas(engine_oltp)
    fact_horas = transform.transformar_fact_horas(
        df_horas, dim_proyecto, dim_usuario, dim_tiempo
    )
    load.cargar_fact_horas(engine_dm, fact_horas)
    logging.info("fact_horas_proyecto cargada")

    # === fact_defectos ===
    df_defectos = extract.obtener_defectos(engine_oltp)
    fact_defectos = transform.transformar_fact_defectos(
        df_defectos, dim_proyecto, dim_fase, dim_severidad, dim_tiempo
    )
    load.cargar_fact_defectos(engine_dm, fact_defectos)
    logging.info("fact_defectos cargada")

    # === fact_kpi_proyecto ===
    # Usamos df_proyectos, df_horas, df_defectos ya cargados
    # Solo consideramos usuarios PM para el dim_pm
    dim_pm = dim_usuario[dim_usuario["rol"] == "PM"]
    fact_kpi = transform.transformar_fact_kpi_proyecto(
        df_proyectos, df_horas, df_defectos,
        dim_cliente, dim_proyecto, dim_pm
    )
    load.cargar_fact_kpi_proyecto(engine_dm, fact_kpi)
    logging.info("fact_kpi_proyecto cargada")

    logging.info("Fin ETL de HECHOS")

if __name__ == "__main__":
    main()
