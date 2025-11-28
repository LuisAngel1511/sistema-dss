import pandas as pd

def obtener_clientes(engine_oltp):
    return pd.read_sql("SELECT * FROM cliente", engine_oltp)

def obtener_usuarios(engine_oltp):
    return pd.read_sql("SELECT * FROM usuario", engine_oltp)

def obtener_fases(engine_oltp):
    return pd.read_sql("SELECT * FROM fase_proyecto", engine_oltp)

def obtener_proyectos(engine_oltp):
    return pd.read_sql("SELECT * FROM proyecto", engine_oltp)

def obtener_fechas_relevantes(engine_oltp):
    query = """
        SELECT fecha_factura AS fecha FROM facturacion_proyecto
        UNION
        SELECT fecha FROM registro_horas
        UNION
        SELECT detectado_en_fecha AS fecha FROM defecto
        UNION
        SELECT fecha_inicio AS fecha FROM proyecto
        UNION
        SELECT fecha_fin_real AS fecha FROM proyecto WHERE fecha_fin_real IS NOT NULL
    """
    return pd.read_sql(query, engine_oltp)

def obtener_facturacion(engine_oltp):
    return pd.read_sql("SELECT * FROM facturacion_proyecto", engine_oltp)

def obtener_registro_horas(engine_oltp):
    return pd.read_sql("SELECT * FROM registro_horas", engine_oltp)

def obtener_defectos(engine_oltp):
    return pd.read_sql("SELECT * FROM defecto", engine_oltp)
