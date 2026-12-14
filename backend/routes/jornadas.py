from flask import Blueprint, redirect, render_template, request, session

from backend.database import conectar_db
from backend.services.jornadas_service import (
    calcular_jornadas,
    calcular_resumen_periodo,
    calcular_totales_diarios,
    filtrar_jornadas,
)


jornadas_bp = Blueprint("jornadas", __name__)


@jornadas_bp.route("/admin/jornadas")
def jornadas():
    if "admin_id" not in session or "empresa_id" not in session:
        return redirect("/admin/login")

    empresa_id = session["empresa_id"]

    empleado_filtro = request.args.get("empleado", "")
    modalidad_filtro = request.args.get("modalidad", "")
    fecha_desde = request.args.get("desde", "")
    fecha_hasta = request.args.get("hasta", "")

    conexion = conectar_db()

    empleados = conexion.execute("""
        SELECT id, nombre
        FROM empleados
        WHERE empresa_id = ?
        ORDER BY nombre
    """, (
        empresa_id,
    )).fetchall()

    fichajes = conexion.execute("""
        SELECT
            fichajes.id,
            empleados.id,
            empleados.nombre,
            fichajes.tipo,
            fichajes.fecha,
            fichajes.hora,
            fichajes.fecha_hora,
            fichajes.modalidad, fichajes.origen_fichaje
        FROM fichajes
        JOIN empleados
            ON fichajes.empleado_id = empleados.id
        WHERE fichajes.fecha_hora IS NOT NULL
        AND empleados.empresa_id = ?
        ORDER BY fichajes.fecha_hora ASC
    """, (
        empresa_id,
    )).fetchall()

    from backend.services.descansos_service import tiempos
    descansos = tiempos(conexion, empresa_id)
    conexion.commit()
    conexion.close()

    jornadas_calculadas = calcular_jornadas(fichajes, descansos)

    jornadas_filtradas = filtrar_jornadas(
        jornadas_calculadas,
        empleado_filtro=empleado_filtro,
        modalidad_filtro=modalidad_filtro,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )

    totales_diarios = calcular_totales_diarios(
        jornadas_filtradas
    )

    resumen = calcular_resumen_periodo(
        jornadas_filtradas,
        totales_diarios
    )

    return render_template(
        "jornadas.html",
        jornadas=jornadas_filtradas,
        totales_diarios=totales_diarios,
        resumen=resumen,
        empleados=empleados,
        empleado_filtro=empleado_filtro,
        modalidad_filtro=modalidad_filtro,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )