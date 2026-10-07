from flask import Blueprint, redirect, render_template, session

from backend.database import conectar_db


admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin")
def panel_admin():
    if "admin_id" not in session:
        return redirect("/admin/login")

    conexion = conectar_db()

    fichajes = conexion.execute("""
        SELECT
            empleados.nombre,
            fichajes.tipo,
            fichajes.fecha,
            fichajes.hora,
            fichajes.firma,
            fichajes.modalidad
        FROM fichajes
        JOIN empleados
            ON fichajes.empleado_id = empleados.id
        ORDER BY fichajes.id DESC
    """).fetchall()

    conexion.close()

    return render_template(
        "registros.html",
        fichajes=fichajes
    )
