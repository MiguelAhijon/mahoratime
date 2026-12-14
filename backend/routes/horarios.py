from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from backend.database import conectar_db
from backend.services.horarios_service import DIAS, guardar_horario, obtener_horarios_empresa
from backend.services.auditoria_service import registrar_evento

horarios_bp = Blueprint("horarios", __name__)


def _admin():
    return session.get("admin_id") and session.get("empresa_id")


@horarios_bp.route("/admin/horarios")
def horarios():
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        empleados = obtener_horarios_empresa(con, session["empresa_id"])
        con.commit()
    finally:
        con.close()
    return render_template("horarios.html", empleados=empleados, dias=DIAS)


@horarios_bp.route("/admin/horarios/<int:empleado_id>/<int:dia>/guardar", methods=["POST"])
def guardar(empleado_id, dia):
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    activo = request.form.get("activo") == "1"
    con = conectar_db()
    try:
        guardar_horario(con, session["empresa_id"], empleado_id, dia, activo,
                        request.form.get("hora_inicio", ""), request.form.get("hora_fin", ""),
                        request.form.get("descanso_minutos", "0"), request.form.get("hora_inicio_2"), request.form.get("hora_fin_2"))
        registrar_evento(con, session["empresa_id"], session["admin_id"], "Horario actualizado", "empleado", empleado_id, f"Día {dia}")
        con.commit()
        flash("Horario guardado correctamente.", "exito")
    except ValueError as exc:
        con.rollback(); flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("horarios.horarios"))
