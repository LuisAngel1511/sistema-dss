from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from sqlalchemy import text
from db.connection import get_engine_dm
import os
import math


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")


#############################################
# HOME
#############################################

@app.route("/")
def index():
    # Redirige visualmente al dashboard
    return render_template("dashboard.html")

#############################################
# DASHBOARD GENERAL
#############################################

@app.route("/dashboard")
def dashboard_view():
    return render_template("dashboard.html")


@app.route("/api/dashboard-kpis")
def api_dashboard_kpis():
    engine = get_engine_dm()

    with engine.connect() as conn:
        # 1) Ingresos totales (desde fact_ingresos)
        res_ing = conn.execute(text("""
            SELECT SUM(monto_ingreso) AS ingresos_totales
            FROM fact_ingresos;
        """)).fetchone()
        ingresos_totales = float(res_ing.ingresos_totales or 0)

        # 2) Proyectos activos (estado = 'En progreso')
        res_proj = conn.execute(text("""
            SELECT COUNT(*) AS proyectos_activos
            FROM dim_proyecto
            WHERE estado_proyecto = 'En progreso';
        """)).fetchone()
        proyectos_activos = int(res_proj.proyectos_activos or 0)

        # 3) ROI promedio para proyectos cerrados
        res_roi = conn.execute(text("""
            SELECT AVG(
                CASE
                    WHEN fk.costo_real IS NOT NULL AND fk.costo_real > 0
                    THEN (fk.ingreso_total - fk.costo_real) / fk.costo_real
                    ELSE NULL
                END
            ) AS roi_promedio
            FROM fact_kpi_proyecto fk
            JOIN dim_proyecto dp
              ON fk.id_proyecto_dim = dp.id_proyecto_dim
            WHERE dp.estado_proyecto = 'Cerrado';
        """)).fetchone()
        roi_promedio = float(res_roi.roi_promedio or 0)

        # 4) Densidad de defectos = defectos / (horas/1000)
        # Defectos SEVEROS para KPI (Alta / Crítica o en producción)
        res_def_sig = conn.execute(text("""
            SELECT
                SUM(fd.conteo_defectos) AS defectos_significativos
            FROM fact_defectos fd
            JOIN dim_severidad_defecto ds
              ON fd.id_severidad_dim = ds.id_severidad_dim
            WHERE ds.nombre_severidad IN ('Alta', 'Critica')
               OR fd.es_defecto_produccion = 1;
        """)).fetchone()

        res_horas = conn.execute(text("""
            SELECT SUM(horas_trabajadas) AS total_horas
            FROM fact_horas_proyecto;
        """)).fetchone()

        defectos_significativos = float(res_def_sig.defectos_significativos or 0)
        total_horas = float(res_horas.total_horas or 0)

        if total_horas > 0:
            densidad_defectos = defectos_significativos / (total_horas / 1000.0)
        else:
            densidad_defectos = 0.0


        # 5) Tendencia de calidad (defectos por mes)
        res_tend = conn.execute(text("""
            SELECT
                dt.anio,
                dt.mes,
                SUM(fd.conteo_defectos) AS total_defectos
            FROM fact_defectos fd
            JOIN dim_tiempo dt ON fd.id_tiempo = dt.id_tiempo
            GROUP BY dt.anio, dt.mes
            ORDER BY dt.anio, dt.mes;
        """))

        tendencia = []
        for r in res_tend:
            label = f"{int(r.anio)}-{int(r.mes):02d}"
            tendencia.append({
                "label": label,
                "valor": int(r.total_defectos or 0)   # <-- ya no acumulamos
            })


        # 6) Ingresos top clientes (para anillo)
        res_top = conn.execute(text("""
            SELECT
                dc.nombre_cliente AS cliente,
                SUM(fi.monto_ingreso) AS ingresos
            FROM fact_ingresos fi
            JOIN dim_cliente dc ON fi.id_cliente_dim = dc.id_cliente_dim
            GROUP BY dc.id_cliente_dim, dc.nombre_cliente
            ORDER BY ingresos DESC;
        """))
        top_clientes = [
            {"cliente": r.cliente, "ingresos": float(r.ingresos or 0)}
            for r in res_top
        ]

        # 7) Balanced Scorecard (calculado a partir de los KPIs)
        # Perspectiva FINANCIERA: ROI objetivo 20%
        meta_roi = 20.0
        estado_roi = roi_promedio * 100
        if estado_roi >= meta_roi:
            semaforo_fin = "Cumplido"
        elif estado_roi >= meta_roi * 0.75:
            semaforo_fin = "En Progreso"
        else:
            semaforo_fin = "Atención"

        # Perspectiva CLIENTES: meta 5 clientes activos
        res_cli = conn.execute(text("""
            SELECT COUNT(*) AS clientes_activos FROM dim_cliente;
        """)).fetchone()
        clientes_activos = int(res_cli.clientes_activos or 0)
        meta_clientes = 5
        if clientes_activos >= meta_clientes:
            semaforo_cli = "Excelente"
        else:
            semaforo_cli = "Atención"

        # Perspectiva PROCESOS: densidad Defectos < 1.0
        meta_densidad = 1.0
        if densidad_defectos < meta_densidad:
            semaforo_proc = "Excelente"
        elif densidad_defectos < meta_densidad * 2:
            semaforo_proc = "Atención"
        else:
            semaforo_proc = "Crítico"

        # Perspectiva APRENDIZAJE: datos estáticos de ejemplo
        meta_hrs_cap = 500   # horas de capacitación objetivo
        estado_hrs_cap = 320 # ejemplo
        if estado_hrs_cap >= meta_hrs_cap:
            semaforo_apre = "Cumplido"
        else:
            semaforo_apre = "En Progreso"

        bsc = [
            {
                "perspectiva": "Financiera",
                "objetivo": "Incrementar rentabilidad operativa",
                "meta": f"{meta_roi:.0f} %",
                "estado_actual": f"{estado_roi:.2f} %",
                "semaforo": semaforo_fin
            },
            {
                "perspectiva": "Clientes",
                "objetivo": "Retención de clientes estratégicos",
                "meta": f"{meta_clientes} clientes activos",
                "estado_actual": f"{clientes_activos} clientes activos",
                "semaforo": semaforo_cli
            },
            {
                "perspectiva": "Procesos",
                "objetivo": "Reducción de tasa de defectos severos por hora",
                "meta": "< 1.0 defectos severos / 1000 hrs",
                "estado_actual": f"{densidad_defectos:.2f} defectos severos / 1000 hrs",
                "semaforo": semaforo_proc
            },
            {
                "perspectiva": "Aprendizaje",
                "objetivo": "Capacitación en Data & AI",
                "meta": f"{meta_hrs_cap} hrs de capacitación",
                "estado_actual": f"{estado_hrs_cap} hrs realizadas",
                "semaforo": semaforo_apre
            }
        ]
    return jsonify({
        "cards": {
            "ingresos_totales": ingresos_totales,
            "roi_promedio": roi_promedio,
            "densidad_defectos": densidad_defectos,
            "proyectos_activos": proyectos_activos
        },
        "tendencia_calidad": tendencia,
        "top_clientes": top_clientes,
        "bsc": bsc
    })

#############################################
# EXPLORADOR OLAP
#############################################

@app.route("/olap")
def olap_view():
    # solo renderiza la plantilla
    return render_template("olap.html")


@app.route("/api/olap")
def api_olap():
    metrica = request.args.get("metrica", "ingresos")   # ingresos, horas, defectos
    dimension = request.args.get("dimension", "cliente")  # cliente, equipo
    anio = request.args.get("anio", "all")  # all, 2020, 2021, ...

    engine = get_engine_dm()

    # Filtro de año (slice)
    filtros = []
    params = {}

    if anio != "all":
        filtros.append("dt.anio = :anio")
        params["anio"] = int(anio)

    where_clause = ""
    if filtros:
        where_clause = "WHERE " + " AND ".join(filtros)

    # Elegir consulta según métrica y dimensión
    if metrica == "ingresos" and dimension == "cliente":
        query = f"""
        SELECT
            dc.nombre_cliente AS etiqueta,
            SUM(fi.monto_ingreso) AS valor
        FROM fact_ingresos fi
        JOIN dim_cliente dc ON fi.id_cliente_dim = dc.id_cliente_dim
        JOIN dim_tiempo dt  ON fi.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY dc.id_cliente_dim, dc.nombre_cliente
        ORDER BY valor DESC;
        """
    elif metrica == "ingresos" and dimension == "equipo":
        # Ingresos por PM / equipo
        query = f"""
        SELECT
            du.nombre_completo AS etiqueta,
            SUM(fi.monto_ingreso) AS valor
        FROM fact_ingresos fi
        JOIN dim_proyecto dp      ON fi.id_proyecto_dim = dp.id_proyecto_dim
        JOIN fact_kpi_proyecto fk ON fk.id_proyecto_dim = dp.id_proyecto_dim
        JOIN dim_usuario du       ON fk.id_pm_dim = du.id_usuario_dim
        JOIN dim_tiempo dt        ON fi.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY du.id_usuario_dim, du.nombre_completo
        ORDER BY valor DESC;
        """
    elif metrica == "horas" and dimension == "cliente":
        query = f"""
        SELECT
            dc.nombre_cliente AS etiqueta,
            SUM(fh.horas_trabajadas) AS valor
        FROM fact_horas_proyecto fh
        JOIN dim_proyecto dp ON fh.id_proyecto_dim = dp.id_proyecto_dim
        JOIN dim_cliente dc  ON dp.id_cliente_dim = dc.id_cliente_dim
        JOIN dim_tiempo dt   ON fh.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY dc.id_cliente_dim, dc.nombre_cliente
        ORDER BY valor DESC;
        """
    elif metrica == "horas" and dimension == "equipo":
        query = f"""
        SELECT
            du.nombre_completo AS etiqueta,
            SUM(fh.horas_trabajadas) AS valor
        FROM fact_horas_proyecto fh
        JOIN dim_usuario du ON fh.id_usuario_dim = du.id_usuario_dim
        JOIN dim_tiempo dt  ON fh.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY du.id_usuario_dim, du.nombre_completo
        ORDER BY valor DESC;
        """
    elif metrica == "defectos" and dimension == "cliente":
        query = f"""
        SELECT
            dc.nombre_cliente AS etiqueta,
            SUM(fd.conteo_defectos) AS valor
        FROM fact_defectos fd
        JOIN dim_proyecto dp ON fd.id_proyecto_dim = dp.id_proyecto_dim
        JOIN dim_cliente dc  ON dp.id_cliente_dim = dc.id_cliente_dim
        JOIN dim_tiempo dt   ON fd.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY dc.id_cliente_dim, dc.nombre_cliente
        ORDER BY valor DESC;
        """
    elif metrica == "defectos" and dimension == "equipo":
        # Defectos por PM / equipo
        query = f"""
        SELECT
            du.nombre_completo AS etiqueta,
            SUM(fd.conteo_defectos) AS valor
        FROM fact_defectos fd
        JOIN dim_proyecto dp      ON fd.id_proyecto_dim = dp.id_proyecto_dim
        JOIN fact_kpi_proyecto fk ON fk.id_proyecto_dim = dp.id_proyecto_dim
        JOIN dim_usuario du       ON fk.id_pm_dim = du.id_usuario_dim
        JOIN dim_tiempo dt        ON fd.id_tiempo = dt.id_tiempo
        {where_clause}
        GROUP BY du.id_usuario_dim, du.nombre_completo
        ORDER BY valor DESC;
        """
    else:
        return jsonify({"error": "Combinación métrica/dimensión no soportada"}), 400

    with engine.connect() as conn:
        result = conn.execute(text(query), params)
        rows = list(result)

    labels = [r.etiqueta for r in rows]
    values = [float(r.valor) for r in rows]
    total = sum(values)

    detalle = [
        {"dimension": r.etiqueta, "valor": float(r.valor)}
        for r in rows
    ]

    return jsonify({
        "labels": labels,
        "values": values,
        "total": total,
        "detalle": detalle
    })
#############################################
# PREDICCIÓN DE DEFECTOS (SOLO PM)
#############################################

@app.route("/prediccion", methods=["GET"])
def prediccion_view():
    if not session.get("pm_autorizado"):
        # mostrar pantalla de login
        return render_template("prediccion_login.html")
    # pantalla de la herramienta de predicción
    return render_template("prediccion.html")


@app.route("/prediccion/login", methods=["POST"])
def prediccion_login():
    password = request.form.get("password", "")
    pm_password = os.getenv("PM_PASSWORD", "pm2025")

    if password == pm_password:
        session["pm_autorizado"] = True
        return redirect(url_for("prediccion_view"))
    else:
        return render_template("prediccion_login.html", error="Contraseña incorrecta"), 401
@app.route("/api/prediccion-defectos", methods=["POST"])
def api_prediccion_defectos():
    if not session.get("pm_autorizado"):
        return jsonify({"error": "Acceso no autorizado"}), 403

    # 1) Intentar obtenerlo por querystring: /api/prediccion-defectos?proyecto_id=3
    proyecto_id = request.args.get("proyecto_id")

    # 2) Si no viene por query, intentar leer JSON en el body: { "proyecto_id": 3 }
    if not proyecto_id:
        data = request.get_json(silent=True) or {}
        proyecto_id = data.get("proyecto_id")

    if not proyecto_id:
        return jsonify({"error": "ID de proyecto es requerido"}), 400

    try:
        proyecto_id = int(proyecto_id)
    except ValueError:
        return jsonify({"error": "ID de proyecto inválido"}), 400


    engine = get_engine_dm()

    try:
        with engine.connect() as conn:
            # 1) Obtener nombre del proyecto y horas estimadas (sumar horas trabajadas)
            row = conn.execute(text("""
                SELECT
                    dp.nombre_proyecto,
                    SUM(fh.horas_trabajadas) AS horas_estimadas
                FROM dim_proyecto dp
                JOIN fact_horas_proyecto fh
                  ON dp.id_proyecto_dim = fh.id_proyecto_dim
                WHERE dp.id_proyecto_dim = :pid
                GROUP BY dp.id_proyecto_dim, dp.nombre_proyecto;
            """), {"pid": proyecto_id}).fetchone()

            if not row:
                return jsonify({"error": "Proyecto no encontrado"}), 404

            proyecto_nombre = row.nombre_proyecto
            horas_estimadas = float(row.horas_estimadas or 0)

            if horas_estimadas <= 0:
                return jsonify({"error": "El proyecto no tiene horas registradas en el Data Mart"}), 400

            # 2) Historial de densidades para estimar sigma de Rayleigh
            res_hist = conn.execute(text("""
                SELECT
                    fk.horas_totales,
                    fk.defectos_totales
                FROM fact_kpi_proyecto fk
                WHERE fk.horas_totales IS NOT NULL
                  AND fk.horas_totales > 0
                  AND fk.defectos_totales IS NOT NULL
                  AND fk.defectos_totales > 0;
            """))

            densidades = []
            for r in res_hist:
                densidad = float(r.defectos_totales) / (float(r.horas_totales) / 1000.0)
                densidades.append(densidad)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    if not densidades:
        return jsonify({"error": "No hay datos históricos suficientes para entrenar el modelo"}), 500

    # 3) Estimación de sigma para Rayleigh
    n = len(densidades)
    suma_cuadrados = sum(d ** 2 for d in densidades)
    sigma_hat = math.sqrt(suma_cuadrados / (2.0 * n))

    # Densidad esperada y percentil 90
    densidad_esperada = sigma_hat * math.sqrt(math.pi / 2.0)
    p = 0.90
    densidad_p90 = sigma_hat * math.sqrt(-2.0 * math.log(1.0 - p))

    # 4) Proyección de defectos para las horas estimadas de ESTE proyecto
    factor_horas = horas_estimadas / 1000.0
    defectos_esperados = densidad_esperada * factor_horas
    defectos_p90 = densidad_p90 * factor_horas

    return jsonify({
        "ok": True,
        "proyecto_nombre": proyecto_nombre,
        "horas_estimadas": horas_estimadas,
        "sigma": sigma_hat,
        "densidad_esperada": densidad_esperada,
        "densidad_p90": densidad_p90,
        "defectos_esperados": defectos_esperados,
        "defectos_p90": defectos_p90
    })


@app.route("/api/proyectos", methods=["GET"])
def api_proyectos():
    engine = get_engine_dm()

    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT
                    dp.id_proyecto_dim AS id,
                    dp.nombre_proyecto AS nombre, 
                    SUM(fh.horas_trabajadas) AS horas_estimadas
                FROM dim_proyecto dp
                JOIN fact_horas_proyecto fh ON dp.id_proyecto_dim = fh.id_proyecto_dim
                GROUP BY dp.id_proyecto_dim, dp.nombre_proyecto  
                ORDER BY horas_estimadas DESC;
            """))

            # Convertimos los resultados a un formato más legible
            proyectos = [{"id": row.id, "nombre": row.nombre, "horas_estimadas": row.horas_estimadas} for row in result]

        return jsonify({"proyectos": proyectos})

    except Exception as e:
        # En caso de error, devolvemos el mensaje de error
        return jsonify({"error": str(e)}), 500
    
@app.route("/prediccion/logout", methods=["GET"])
def prediccion_logout():
    session.pop("pm_autorizado", None)
    return redirect(url_for("prediccion_view"))




#############################################
# MAIN
#############################################

if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=8080)
