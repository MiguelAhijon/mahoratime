from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template,
    request, send_file, session, url_for,
)

from backend.database import conectar_db
from backend.services.documentos_service import (
    CATEGORIAS,
    guardar_pdf,
    listar_accesos_empresa,
    listar_documentos_empleado,
    listar_documentos_empresa,
    obtener_acceso_por_token,
    obtener_documento,
    obtener_o_crear_acceso,
    revisar_documento,
    ruta_documento,
)


documentos_bp = Blueprint("documentos", __name__)


def _admin():
    return session.get("admin_id") and session.get("empresa_id")


@documentos_bp.route("/admin/documentos")
def admin_documentos():
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        documentos = listar_documentos_empresa(con, session["empresa_id"])
        accesos = listar_accesos_empresa(con, session["empresa_id"])
        con.commit()
    finally:
        con.close()
    base_publica = current_app.config.get("PUBLIC_BASE_URL", request.url_root.rstrip("/"))
    return render_template(
        "documentos.html",
        documentos=documentos,
        accesos=accesos,
        categorias=CATEGORIAS,
        base_publica=base_publica.rstrip("/"),
    )


@documentos_bp.route("/admin/documentos/enviar", methods=["POST"])
def admin_enviar_documento():
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    try:
        empleado_id = int(request.form.get("empleado_id", "0"))
    except ValueError:
        empleado_id = 0
    con = conectar_db()
    try:
        guardar_pdf(
            con,
            empresa_id=session["empresa_id"],
            empleado_id=empleado_id,
            archivo=request.files.get("archivo"),
            titulo=request.form.get("titulo"),
            categoria=request.form.get("categoria"),
            remitente_tipo="admin",
            administrador_id=session["admin_id"],
        )
        con.commit()
        flash("Documento enviado al empleado correctamente.", "exito")
    except ValueError as exc:
        con.rollback()
        flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("documentos.admin_documentos"))


@documentos_bp.route("/admin/documentos/acceso/<int:empleado_id>", methods=["POST"])
def admin_crear_acceso(empleado_id):
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    regenerar = request.form.get("regenerar") == "1"
    con = conectar_db()
    try:
        obtener_o_crear_acceso(con, session["empresa_id"], empleado_id, regenerar=regenerar)
        con.commit()
        flash(
            "Acceso documental renovado." if regenerar else "Acceso documental preparado.",
            "exito",
        )
    except ValueError as exc:
        con.rollback()
        flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("documentos.admin_documentos"))


@documentos_bp.route("/admin/documentos/<int:documento_id>/revisar", methods=["POST"])
def admin_revisar(documento_id):
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        revisar_documento(
            con,
            session["empresa_id"],
            documento_id,
            session["admin_id"],
            request.form.get("estado", ""),
            request.form.get("comentario", ""),
        )
        con.commit()
        flash("Documento revisado correctamente.", "exito")
    except ValueError as exc:
        con.rollback()
        flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("documentos.admin_documentos"))


@documentos_bp.route("/admin/documentos/<int:documento_id>/descargar")
def admin_descargar(documento_id):
    if not _admin():
        return redirect(url_for("auth.login_admin"))
    con = conectar_db()
    try:
        documento = obtener_documento(con, documento_id, session["empresa_id"])
    finally:
        con.close()
    if not documento:
        abort(404)
    ruta = ruta_documento(documento)
    if not ruta.is_file():
        abort(404)
    return send_file(ruta, mimetype="application/pdf", as_attachment=True, download_name=documento[3])


@documentos_bp.route("/documentos/empleado/<token>")
def portal_empleado(token):
    # Compatibilidad con enlaces documentales ya creados.
    return redirect(url_for("empleado_portal.portal", token=token) + "#documentos")


@documentos_bp.route("/documentos/empleado/<token>/enviar", methods=["POST"])
def portal_empleado_enviar(token):
    con = conectar_db()
    try:
        acceso = obtener_acceso_por_token(con, token)
        if not acceso or not acceso[4]:
            abort(404)
        guardar_pdf(
            con,
            empresa_id=acceso[1],
            empleado_id=acceso[2],
            archivo=request.files.get("archivo"),
            titulo=request.form.get("titulo"),
            categoria=request.form.get("categoria"),
            remitente_tipo="empleado",
            administrador_id=None,
        )
        con.commit()
        flash("Documento enviado a administración. Queda pendiente de revisión.", "exito")
    except ValueError as exc:
        con.rollback()
        flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("documentos.portal_empleado", token=token))


@documentos_bp.route("/documentos/empleado/<token>/<int:documento_id>/descargar")
def portal_empleado_descargar(token, documento_id):
    con = conectar_db()
    try:
        acceso = obtener_acceso_por_token(con, token)
        if not acceso or not acceso[4]:
            abort(404)
        documento = obtener_documento(con, documento_id, acceso[1], empleado_id=acceso[2])
        con.commit()
    finally:
        con.close()
    if not documento:
        abort(404)
    ruta = ruta_documento(documento)
    if not ruta.is_file():
        abort(404)
    return send_file(ruta, mimetype="application/pdf", as_attachment=True, download_name=documento[3])


def _empleado_sesion():
    empleado_id = session.get("empleado_id")
    empresa_id = session.get("empleado_empresa_id")
    if not empleado_id or not empresa_id:
        return None
    return int(empresa_id), int(empleado_id)


@documentos_bp.route("/mi-area/documentos/enviar", methods=["POST"])
def empleado_enviar_documento():
    identidad = _empleado_sesion()
    if not identidad:
        return redirect(url_for("cuenta.acceso"))
    empresa_id, empleado_id = identidad
    con = conectar_db()
    try:
        guardar_pdf(
            con, empresa_id=empresa_id, empleado_id=empleado_id,
            archivo=request.files.get("archivo"), titulo=request.form.get("titulo"),
            categoria=request.form.get("categoria"), remitente_tipo="empleado", administrador_id=None,
        )
        con.commit()
        flash("Documento enviado a administración. Queda pendiente de revisión.", "exito")
    except ValueError as exc:
        con.rollback(); flash(str(exc), "error")
    finally:
        con.close()
    return redirect(url_for("empleado_portal.mi_area") + "#documentos")


@documentos_bp.route("/mi-area/documentos/<int:documento_id>/descargar")
def empleado_descargar_documento(documento_id):
    identidad = _empleado_sesion()
    if not identidad:
        return redirect(url_for("cuenta.acceso"))
    empresa_id, empleado_id = identidad
    con = conectar_db()
    try:
        documento = obtener_documento(con, documento_id, empresa_id, empleado_id=empleado_id)
    finally:
        con.close()
    if not documento:
        abort(404)
    ruta = ruta_documento(documento)
    if not ruta.is_file():
        abort(404)
    return send_file(ruta, mimetype="application/pdf", as_attachment=True, download_name=documento[3])
