import io
import secrets
from datetime import datetime, timedelta

import qrcode
from flask import (
    Blueprint, current_app, jsonify, redirect, render_template,
    request, send_file, session, url_for,
)

from backend.database import conectar_db
from backend.services.empresa_service import obtener_empresa_activa_por_slug
from backend.services.terminal_service import (
    obtener_terminal_por_id,
    obtener_terminal_por_token,
)

terminal_bp = Blueprint("terminal", __name__)
DURACION_SOLICITUD_MINUTOS = 3


def normalizar_empleado_id(valor):
    try:
        empleado_id = int(valor)
    except (TypeError, ValueError):
        return None
    return empleado_id if empleado_id > 0 else None


def _terminal_de_sesion(conexion, empresa_id=None):
    terminal_id = session.get("terminal_id")
    terminal_empresa_id = session.get("terminal_empresa_id")
    if not terminal_id or not terminal_empresa_id:
        return None
    terminal = obtener_terminal_por_id(conexion, terminal_id)
    if terminal is None or terminal[1] != terminal_empresa_id:
        session.pop("terminal_id", None)
        session.pop("terminal_empresa_id", None)
        return None
    if empresa_id is not None and terminal[1] != empresa_id:
        return None
    return terminal


def _crear_desafio_para_terminal(conexion, terminal, datos):
    empleado_id = normalizar_empleado_id(datos.get("empleado_id"))
    tipo = str(datos.get("tipo", "")).strip().lower()
    modalidad = str(datos.get("modalidad", "")).strip().lower()

    if empleado_id is None:
        return jsonify({"ok": False, "error": "Debes seleccionar un empleado válido."}), 400
    if tipo not in ("entrada", "salida"):
        return jsonify({"ok": False, "error": "El tipo de fichaje no es válido."}), 400
    if tipo == "entrada" and modalidad not in ("presencial", "teletrabajo"):
        return jsonify({"ok": False, "error": "Debes seleccionar una modalidad de trabajo válida."}), 400
    if tipo == "salida":
        modalidad = ""

    empresa_id = terminal[1]
    empleado = conexion.execute("""
        SELECT id, nombre, activo
        FROM empleados
        WHERE id = ? AND empresa_id = ?
    """, (empleado_id, empresa_id)).fetchone()
    if not empleado:
        return jsonify({"ok": False, "error": "El empleado seleccionado no existe."}), 404
    if empleado[2] != 1:
        return jsonify({"ok": False, "error": "El empleado está inactivo."}), 403

    credenciales_activas = conexion.execute("""
        SELECT COUNT(*) FROM credenciales_webauthn
        WHERE empleado_id = ? AND activo = 1
    """, (empleado_id,)).fetchone()[0]
    if credenciales_activas == 0:
        return jsonify({"ok": False, "error": "Este empleado no tiene ninguna passkey activa."}), 409

    token = secrets.token_urlsafe(32)
    ahora = datetime.now()
    fecha_creacion = ahora.strftime("%Y-%m-%d %H:%M:%S")
    fecha_expiracion = (ahora + timedelta(minutes=DURACION_SOLICITUD_MINUTOS)).strftime("%Y-%m-%d %H:%M:%S")

    conexion.execute("""
        INSERT INTO desafios_fichaje (
            token, empleado_id, tipo, modalidad, fecha_creacion, fecha_expiracion,
            usado, fecha_uso, origen, challenge, verificado, fecha_verificacion,
            credential_id, terminal_id
        ) VALUES (?, ?, ?, ?, ?, ?, 0, NULL, 'terminal', NULL, 0, NULL, NULL, ?)
    """, (
        token, empleado_id, tipo, modalidad or None, fecha_creacion,
        fecha_expiracion, terminal[0],
    ))
    conexion.commit()

    url_autorizacion = current_app.config["PUBLIC_BASE_URL"] + url_for(
        "terminal.autorizar_desafio_terminal", token=token
    )
    url_qr = url_for("terminal.qr_desafio_terminal", token=token)
    url_estado = url_for("terminal.estado_desafio_terminal", token=token)

    return jsonify({
        "ok": True,
        "token": token,
        "empleado": {"id": empleado[0], "nombre": empleado[1]},
        "tipo": tipo,
        "modalidad": modalidad or None,
        "expira_en_segundos": DURACION_SOLICITUD_MINUTOS * 60,
        "url_autorizacion": url_autorizacion,
        "url_qr": url_qr,
        "url_estado": url_estado,
    })


@terminal_bp.route("/terminal/<token_terminal>", methods=["GET"])
def pagina_terminal(token_terminal):
    token_terminal = str(token_terminal).strip()
    if not token_terminal:
        return "El terminal no es válido.", 404
    conexion = conectar_db()
    try:
        terminal = obtener_terminal_por_token(conexion, token_terminal)
        if terminal is None:
            return "El terminal no existe o está desactivado.", 404
        empresa = conexion.execute("""
            SELECT slug FROM empresas
            WHERE id = ? AND activo = 1 LIMIT 1
        """, (terminal[1],)).fetchone()
        if not empresa:
            return "La empresa del terminal no está disponible.", 404
        # Este navegador queda emparejado con el terminal.
        # La sesión se hace permanente para que el emparejamiento
        # sobreviva al acceso y cierre de la administración.
        session["terminal_id"] = terminal[0]
        session["terminal_empresa_id"] = terminal[1]
        session.permanent = True

        return redirect(
            url_for(
                "fichajes.inicio_empresa",
                slug=empresa[0],
            )
        )
    finally:
        conexion.close()


@terminal_bp.route("/e/<slug>/terminal/desafio", methods=["POST"])
def crear_desafio_terminal_sesion(slug):
    conexion = conectar_db()
    try:
        empresa = obtener_empresa_activa_por_slug(conexion, slug)
        if empresa is None:
            return jsonify({"ok": False, "error": "La empresa no existe o está desactivada."}), 404
        terminal = _terminal_de_sesion(conexion, empresa[0])
        if terminal is None:
            return jsonify({"ok": False, "error": "Este navegador no está autorizado como terminal de esta empresa."}), 403
        datos = request.get_json(silent=True) or {}
        return _crear_desafio_para_terminal(conexion, terminal, datos)
    finally:
        conexion.close()


@terminal_bp.route("/terminal/<token_terminal>/desafio", methods=["POST"])
def crear_desafio_terminal(token_terminal):
    # Compatibilidad temporal: exige que el navegador ya esté emparejado
    # con exactamente ese terminal. El frontend nuevo ya no usa esta ruta.
    conexion = conectar_db()
    try:
        terminal_token = obtener_terminal_por_token(conexion, token_terminal)
        terminal_sesion = _terminal_de_sesion(conexion)
        if terminal_token is None:
            return jsonify({"ok": False, "error": "El terminal no existe o está desactivado."}), 404
        if terminal_sesion is None or terminal_sesion[0] != terminal_token[0]:
            return jsonify({"ok": False, "error": "Este navegador no está autorizado para utilizar este terminal."}), 403
        datos = request.get_json(silent=True) or {}
        return _crear_desafio_para_terminal(conexion, terminal_sesion, datos)
    finally:
        conexion.close()


@terminal_bp.route("/terminal/desafio/<token>/autorizar", methods=["GET"])
def autorizar_desafio_terminal(token):
    token = str(token).strip()
    if not token:
        return "La autorización no es válida.", 400
    conexion = conectar_db()
    try:
        desafio = conexion.execute("""
            SELECT d.empleado_id, d.tipo, d.modalidad, d.fecha_expiracion,
                   d.usado, d.verificado, e.nombre
            FROM desafios_fichaje d
            JOIN empleados e ON e.id = d.empleado_id
            WHERE d.token = ? AND d.origen = 'terminal'
        """, (token,)).fetchone()
        if not desafio:
            return "La autorización no existe.", 404
        try:
            fecha_expiracion = datetime.strptime(desafio[3], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return "La autorización no es válida.", 400
        if datetime.now() > fecha_expiracion:
            return "La autorización ha caducado.", 410
        if desafio[4] == 1:
            return "La autorización ya ha sido utilizada.", 410
        return render_template(
            "autorizar_terminal.html", token=token, empleado_id=desafio[0],
            empleado_nombre=desafio[6], tipo=desafio[1], modalidad=desafio[2],
            ya_verificado=(desafio[5] == 1),
        )
    finally:
        conexion.close()


@terminal_bp.route("/terminal/desafio/<token>/qr", methods=["GET"])
def qr_desafio_terminal(token):
    token = str(token).strip()
    if not token:
        return "La solicitud no es válida.", 400
    conexion = conectar_db()
    try:
        desafio = conexion.execute("""
            SELECT fecha_expiracion, usado FROM desafios_fichaje
            WHERE token = ? AND origen = 'terminal'
        """, (token,)).fetchone()
        if not desafio:
            return "La solicitud no existe.", 404
        try:
            fecha_expiracion = datetime.strptime(desafio[0], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return "La solicitud no es válida.", 400
        if datetime.now() > fecha_expiracion:
            return "La solicitud ha caducado.", 410
        if desafio[1] == 1:
            return "La solicitud ya ha sido utilizada.", 410

        url_autorizacion = current_app.config["PUBLIC_BASE_URL"] + url_for(
            "terminal.autorizar_desafio_terminal", token=token
        )
        qr = qrcode.QRCode(
            version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8, border=4,
        )
        qr.add_data(url_autorizacion)
        qr.make(fit=True)
        imagen = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        imagen.save(buffer, format="PNG")
        buffer.seek(0)
        return send_file(buffer, mimetype="image/png", max_age=0)
    finally:
        conexion.close()


@terminal_bp.route("/terminal/desafio/<token>/estado", methods=["GET"])
def estado_desafio_terminal(token):
    token = str(token).strip()
    if not token:
        return jsonify({"ok": False, "error": "El token no es válido."}), 400
    conexion = conectar_db()
    try:
        desafio = conexion.execute("""
            SELECT d.empleado_id, d.tipo, d.modalidad, d.fecha_expiracion,
                   d.usado, d.verificado, d.credential_id, d.origen, e.nombre
            FROM desafios_fichaje d
            JOIN empleados e ON e.id = d.empleado_id
            WHERE d.token = ? AND d.origen = 'terminal'
        """, (token,)).fetchone()
        if not desafio:
            return jsonify({"ok": False, "error": "La solicitud de terminal no existe."}), 404
        try:
            fecha_expiracion = datetime.strptime(desafio[3], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "La solicitud de terminal no es válida."}), 400
        caducado = datetime.now() > fecha_expiracion
        if desafio[4] == 1:
            estado = "usado"
        elif caducado:
            estado = "caducado"
        elif desafio[5] == 1:
            estado = "verificado"
        else:
            estado = "pendiente"
        return jsonify({
            "ok": True, "estado": estado,
            "empleado": {"id": desafio[0], "nombre": desafio[8]},
            "tipo": desafio[1], "modalidad": desafio[2],
            "verificado": desafio[5] == 1, "usado": desafio[4] == 1,
        })
    finally:
        conexion.close()
