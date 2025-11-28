import pandas as pd

def transformar_dim_cliente(df_clientes):
    df = df_clientes.copy()
    df = df.rename(columns={
        "id_cliente": "id_cliente_origen",
        "nombre": "nombre_cliente",
        "estado": "estado_cliente"
    })
    return df[[
        "id_cliente_origen",
        "nombre_cliente",
        "sector",
        "pais",
        "ciudad",
        "estado_cliente"
    ]]

def transformar_dim_usuario(df_usuarios):
    df = df_usuarios.copy()
    df["nombre_completo"] = df["nombre"] + " " + df["apellido"]
    df = df.rename(columns={
        "id_usuario": "id_usuario_origen"
    })
    return df[[
        "id_usuario_origen",
        "nombre_completo",
        "rol",
        "activo"
    ]]

def transformar_dim_fase(df_fases):
    df = df_fases.copy()
    df = df.rename(columns={
        "id_fase": "id_fase_origen"
    })
    return df[["id_fase_origen", "nombre_fase"]]

def crear_dim_severidad():
    return pd.DataFrame({
        "nombre_severidad": ["Baja", "Media", "Alta", "Critica"]
    })

def transformar_dim_tiempo(df_fechas):
    # Queremos cubrir 2020-01-01 a 2026-12-31
    fecha_inicio = pd.to_datetime("2020-01-01")
    fecha_fin = pd.to_datetime("2026-12-31")
    rango = pd.date_range(start=fecha_inicio, end=fecha_fin, freq="D")

    df = pd.DataFrame({"fecha": rango})
    df["anio"] = df["fecha"].dt.year
    df["mes"] = df["fecha"].dt.month
    df["nombre_mes"] = df["fecha"].dt.month_name()
    df["trimestre"] = ((df["mes"] - 1) // 3) + 1
    return df[["fecha", "anio", "mes", "nombre_mes", "trimestre"]]

def transformar_dim_proyecto(df_proyectos, dim_cliente):
    df = df_proyectos.merge(
        dim_cliente[["id_cliente_dim", "id_cliente_origen"]],
        left_on="id_cliente",
        right_on="id_cliente_origen",
        how="left"
    )
    df_out = pd.DataFrame()
    df_out["id_proyecto_origen"] = df["id_proyecto"]
    df_out["nombre_proyecto"] = df["nombre"]
    df_out["id_cliente_dim"] = df["id_cliente_dim"]
    df_out["estado_proyecto"] = df["estado"]
    df_out["fecha_inicio"] = df["fecha_inicio"]
    df_out["fecha_fin_estimado"] = df["fecha_fin_estimado"]
    df_out["fecha_fin_real"] = df["fecha_fin_real"]
    return df_out

def transformar_fact_ingresos(df_facturacion, df_proyectos, dim_cliente, dim_proyecto, dim_tiempo):
    df = df_facturacion.merge(
        df_proyectos,
        left_on="id_proyecto",
        right_on="id_proyecto",
        how="left",
        suffixes=("_fact", "_proy")
    )

    df = df.merge(
        dim_cliente[["id_cliente_dim", "id_cliente_origen"]],
        left_on="id_cliente",
        right_on="id_cliente_origen",
        how="left"
    )

    df = df.merge(
        dim_proyecto[["id_proyecto_dim", "id_proyecto_origen"]],
        left_on="id_proyecto",
        right_on="id_proyecto_origen",
        how="left"
    )

    df = df.merge(
        dim_tiempo[["id_tiempo", "fecha"]],
        left_on="fecha_factura",
        right_on="fecha",
        how="left"
    )

    fact = pd.DataFrame()
    fact["id_tiempo"] = df["id_tiempo"]
    fact["id_cliente_dim"] = df["id_cliente_dim"]
    fact["id_proyecto_dim"] = df["id_proyecto_dim"]
    fact["monto_ingreso"] = df["monto"]

    return fact.dropna(subset=["id_tiempo", "id_cliente_dim", "id_proyecto_dim"])


def transformar_fact_horas(df_horas, dim_proyecto, dim_usuario, dim_tiempo):
    df = df_horas.merge(
        dim_proyecto[["id_proyecto_dim", "id_proyecto_origen"]],
        left_on="id_proyecto",
        right_on="id_proyecto_origen",
        how="left"
    )

    df = df.merge(
        dim_usuario[["id_usuario_dim", "id_usuario_origen"]],
        left_on="id_usuario",
        right_on="id_usuario_origen",
        how="left"
    )

    df = df.merge(
        dim_tiempo[["id_tiempo", "fecha"]],
        left_on="fecha",
        right_on="fecha",
        how="left"
    )

    fact = pd.DataFrame()
    fact["id_tiempo"] = df["id_tiempo"]
    fact["id_proyecto_dim"] = df["id_proyecto_dim"]
    fact["id_usuario_dim"] = df["id_usuario_dim"]
    fact["horas_trabajadas"] = df["horas_trabajadas"]
    fact["tipo_actividad"] = df["tipo_actividad"]

    return fact.dropna(subset=["id_tiempo", "id_proyecto_dim", "id_usuario_dim"])


def transformar_fact_defectos(df_defectos, dim_proyecto, dim_fase, dim_severidad, dim_tiempo):
    df = df_defectos.merge(
        dim_proyecto[["id_proyecto_dim", "id_proyecto_origen"]],
        left_on="id_proyecto",
        right_on="id_proyecto_origen",
        how="left"
    )

    df = df.merge(
        dim_fase[["id_fase_dim", "id_fase_origen"]],
        left_on="id_fase",
        right_on="id_fase_origen",
        how="left"
    )

    df = df.merge(
        dim_severidad[["id_severidad_dim", "nombre_severidad"]],
        left_on="severidad",
        right_on="nombre_severidad",
        how="left"
    )

    df = df.merge(
        dim_tiempo[["id_tiempo", "fecha"]],
        left_on="detectado_en_fecha",
        right_on="fecha",
        how="left"
    )

    fact = pd.DataFrame()
    fact["id_tiempo"] = df["id_tiempo"]
    fact["id_proyecto_dim"] = df["id_proyecto_dim"]
    fact["id_fase_dim"] = df["id_fase_dim"]
    fact["id_severidad_dim"] = df["id_severidad_dim"]
    fact["es_defecto_produccion"] = df["es_defecto_produccion"]
    fact["conteo_defectos"] = 1

    return fact.dropna(subset=["id_tiempo", "id_proyecto_dim"])


def transformar_fact_kpi_proyecto(df_proyectos, df_horas, df_defectos,
                                  dim_cliente, dim_proyecto, dim_usuario_pm):
    # Agregamos horas por proyecto
    horas_por_proyecto = df_horas.groupby("id_proyecto", as_index=False)["horas_trabajadas"].sum()
    horas_por_proyecto = horas_por_proyecto.rename(columns={"horas_trabajadas": "horas_totales"})

    # Agregamos defectos por proyecto
    def_por_proyecto = df_defectos.groupby("id_proyecto", as_index=False).agg(
        defectos_totales=("id_defecto", "count"),
        defectos_produccion=("es_defecto_produccion", lambda x: (x == 1).sum())
    )

    df = df_proyectos.merge(
        horas_por_proyecto,
        on="id_proyecto",
        how="left"
    ).merge(
        def_por_proyecto,
        on="id_proyecto",
        how="left"
    )

    # Join con dims
    df = df.merge(
        dim_cliente[["id_cliente_dim", "id_cliente_origen"]],
        left_on="id_cliente",
        right_on="id_cliente_origen",
        how="left"
    ).merge(
        dim_proyecto[["id_proyecto_dim", "id_proyecto_origen"]],
        left_on="id_proyecto",
        right_on="id_proyecto_origen",
        how="left"
    ).merge(
        dim_usuario_pm[["id_usuario_dim", "id_usuario_origen"]],
        left_on="id_pm",
        right_on="id_usuario_origen",
        how="left"
    )

    fact = pd.DataFrame()
    fact["id_proyecto_dim"] = df["id_proyecto_dim"]
    fact["id_cliente_dim"] = df["id_cliente_dim"]
    fact["id_pm_dim"] = df["id_usuario_dim"]
    fact["presupuesto"] = df["presupuesto"]
    fact["costo_real"] = df["costo_real"]
    fact["ingreso_total"] = df["ingreso_total"]
    fact["horas_totales"] = df["horas_totales"].fillna(0)
    fact["defectos_totales"] = df["defectos_totales"].fillna(0).astype(int)
    fact["defectos_produccion"] = df["defectos_produccion"].fillna(0).astype(int)
    fact["fecha_corte"] = pd.to_datetime("2025-01-01")  # o pd.Timestamp.today()

    return fact