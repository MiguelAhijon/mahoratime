from flask import Blueprint, redirect, render_template, session, url_for
from backend.database import conectar_db
from backend.services.auditoria_service import obtener_eventos_empresa

auditoria_bp = Blueprint("auditoria", __name__)

@auditoria_bp.route("/admin/auditoria")
def auditoria():
    if not session.get("admin_id") or not session.get("empresa_id"):
        return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        eventos = obtener_eventos_empresa(con, session["empresa_id"])
    finally:
        con.close()
    return render_template("auditoria.html", eventos=eventos)
