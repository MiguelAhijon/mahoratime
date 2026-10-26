from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from backend.database import conectar_db
from backend.services.ausencias_service import crear_ausencia, cambiar_estado_ausencia, obtener_ausencias
from backend.services.auditoria_service import registrar_evento

ausencias_bp = Blueprint("ausencias", __name__)


def _admin():
    return session.get("admin_id") and session.get("empresa_id")


@ausencias_bp.route("/admin/ausencias")
def ausencias():
    if not _admin(): return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        empleados = con.execute("SELECT id,nombre FROM empleados WHERE empresa_id=? AND activo=1 ORDER BY nombre", (session["empresa_id"],)).fetchall()
        filas = obtener_ausencias(con, session["empresa_id"])
    finally: con.close()
    return render_template("ausencias.html", empleados=empleados, ausencias=filas)


@ausencias_bp.route("/admin/ausencias/nueva", methods=["POST"])
def nueva():
    if not _admin(): return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        aid = crear_ausencia(con, session["empresa_id"], int(request.form.get("empleado_id", "0")), request.form.get("tipo", ""), request.form.get("fecha_inicio", ""), request.form.get("fecha_fin", ""), request.form.get("motivo", "").strip(), session["admin_id"])
        registrar_evento(con, session["empresa_id"], session["admin_id"], "Ausencia creada", "ausencia", aid)
        con.commit(); flash("Ausencia registrada.", "exito")
    except (ValueError, TypeError) as exc:
        con.rollback(); flash(str(exc), "error")
    finally: con.close()
    return redirect(url_for("ausencias.ausencias"))


@ausencias_bp.route("/admin/ausencias/<int:ausencia_id>/estado", methods=["POST"])
def estado(ausencia_id):
    if not _admin(): return redirect(url_for("auth.login_admin"))
    nuevo = request.form.get("estado", "")
    con = conectar_db()
    try:
        cambiar_estado_ausencia(con, session["empresa_id"], ausencia_id, nuevo, request.form.get("observaciones", "").strip())
        registrar_evento(con, session["empresa_id"], session["admin_id"], f"Ausencia {nuevo}", "ausencia", ausencia_id)
        con.commit(); flash("Estado actualizado.", "exito")
    except ValueError as exc:
        con.rollback(); flash(str(exc), "error")
    finally: con.close()
    return redirect(url_for("ausencias.ausencias"))
