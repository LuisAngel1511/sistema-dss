def cargar_dim_cliente(engine_dm, df_dim_cliente):
    df_dim_cliente.to_sql("dim_cliente", engine_dm, if_exists="append", index=False)

def cargar_dim_usuario(engine_dm, df_dim_usuario):
    df_dim_usuario.to_sql("dim_usuario", engine_dm, if_exists="append", index=False)

def cargar_dim_fase(engine_dm, df_dim_fase):
    df_dim_fase.to_sql("dim_fase", engine_dm, if_exists="append", index=False)

def cargar_dim_severidad(engine_dm, df_dim_severidad):
    df_dim_severidad.to_sql("dim_severidad_defecto", engine_dm, if_exists="append", index=False)

def cargar_dim_tiempo(engine_dm, df_dim_tiempo):
    df_dim_tiempo.to_sql("dim_tiempo", engine_dm, if_exists="append", index=False)

def cargar_dim_proyecto(engine_dm, df_dim_proyecto):
    df_dim_proyecto.to_sql("dim_proyecto", engine_dm, if_exists="append", index=False)

def cargar_fact_ingresos(engine_dm, df_fact_ingresos):
    df_fact_ingresos.to_sql("fact_ingresos", engine_dm, if_exists="append", index=False)

def cargar_fact_horas(engine_dm, df_fact_horas):
    df_fact_horas.to_sql("fact_horas_proyecto", engine_dm, if_exists="append", index=False)

def cargar_fact_defectos(engine_dm, df_fact_defectos):
    df_fact_defectos.to_sql("fact_defectos", engine_dm, if_exists="append", index=False)

def cargar_fact_kpi_proyecto(engine_dm, df_fact_kpi):
    df_fact_kpi.to_sql("fact_kpi_proyecto", engine_dm, if_exists="append", index=False)