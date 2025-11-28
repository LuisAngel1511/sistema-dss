import logging
from db.connection import get_engine_oltp, get_engine_dm
import etl.extract as extract
import etl.transform as transform
import etl.load as load

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    filename="etl_dimensiones.log",
    filemode="a"
)

def main():
    logging.info("Inicio ETL de DIMENSIONES")

    engine_oltp = get_engine_oltp()
    engine_dm = get_engine_dm()

    # 1) Cliente
    df_clientes = extract.obtener_clientes(engine_oltp)
    df_dim_cliente = transform.transformar_dim_cliente(df_clientes)
    load.cargar_dim_cliente(engine_dm, df_dim_cliente)
    logging.info("dim_cliente cargada")

    # 2) Usuario
    df_usuarios = extract.obtener_usuarios(engine_oltp)
    df_dim_usuario = transform.transformar_dim_usuario(df_usuarios)
    load.cargar_dim_usuario(engine_dm, df_dim_usuario)
    logging.info("dim_usuario cargada")

    # 3) Fase
    df_fases = extract.obtener_fases(engine_oltp)
    df_dim_fase = transform.transformar_dim_fase(df_fases)
    load.cargar_dim_fase(engine_dm, df_dim_fase)
    logging.info("dim_fase cargada")

    # 4) Severidad (estática)
    df_dim_severidad = transform.crear_dim_severidad()
    load.cargar_dim_severidad(engine_dm, df_dim_severidad)
    logging.info("dim_severidad_defecto cargada")

    # 5) Tiempo (2020-2026)
    df_fechas = extract.obtener_fechas_relevantes(engine_oltp)
    df_dim_tiempo = transform.transformar_dim_tiempo(df_fechas)
    load.cargar_dim_tiempo(engine_dm, df_dim_tiempo)
    logging.info("dim_tiempo cargada")

    # 6) Proyecto (requiere dim_cliente ya cargada)
    import pandas as pd
    dim_cliente = pd.read_sql("SELECT * FROM dim_cliente", engine_dm)
    df_proyectos = extract.obtener_proyectos(engine_oltp)
    df_dim_proyecto = transform.transformar_dim_proyecto(df_proyectos, dim_cliente)
    load.cargar_dim_proyecto(engine_dm, df_dim_proyecto)
    logging.info("dim_proyecto cargada")

    logging.info("Fin ETL de DIMENSIONES")

if __name__ == "__main__":
    main()
