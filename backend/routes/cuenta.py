import secrets
import hashlib
import io
import base64
import qrcode
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash
from webauthn import generate_authentication_options, options_to_json, verify_authentication_response
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import PublicKeyCredentialDescriptor, UserVerificationRequirement

from backend.database import conectar_db
from backend.extensions import limiter
from backend.services.empleado_cuenta_service import (
    asegurar_estructura_cuentas_empleado,
    marcar_ultimo_acceso,
    normalizar_email,
    obtener_cuenta_por_email,
    listar_cuentas_por_email,
)

cuenta_bp = Blueprint("cuenta", __name__)


def _limpiar_sesion_usuario():
    claves = [k for k in list(session.keys()) if k.startswith("empleado_") or k.startswith("portal_")]
    for clave in claves:
        session.pop(clave, None)


@cuenta_bp.route("/cuenta", methods=["GET"])
def acceso():
    if session.get("empleado_id") and session.get("empleado_empresa_id"):
        return redirect(url_for("empleado_portal.mi_area"))
    if session.get("admin_id") and session.get("empresa_id"):
        return redirect(url_for("admin.panel_admin"))
    return render_template("cuenta_login.html")


@cuenta_bp.route("/cuenta/identificar", methods=["POST"])
@limiter.limit("10 per minute")
def identificar():
    datos = request.get_json(silent=True) or {}
    identificador = normalizar_email(datos.get("identificador"))
    if not identificador:
        return jsonify(ok=False, error="Introduce tu correo electrónico."), 400
    con = conectar_db()
    try:
        asegurar_estructura_cuentas_empleado(con)
        cuentas = listar_cuentas_por_email(con, identificador)
        opciones = []
        for cuenta in cuentas:
            total = con.execute(
                "SELECT COUNT(*) FROM credenciales_webauthn WHERE empleado_id=? AND activo=1",
                (cuenta[1],),
            ).fetchone()[0]
            opciones.append({"empresa_id": cuenta[2], "empresa": cuenta[9] or cuenta[10],
                             "nombre": cuenta[5], "passkeys": total})
        if opciones:
            con.commit()
            return jsonify(ok=True, tipo="empleado", empresas=opciones)
        con.commit()
    finally:
        con.close()
    return jsonify(ok=False, error="No encontramos una cuenta de empleado activa con ese correo."), 404


@cuenta_bp.route("/cuenta/admin", methods=["POST"])
@limiter.limit("5 per minute")
def acceso_admin():
    slug = request.form.get("empresa", "").strip().lower()
    usuario = request.form.get("usuario", "").strip()
    password = request.form.get("password", "")
    if not slug or not usuario or not password:
        return render_template(
            "cuenta_login.html", mensaje_error="Introduce empresa, usuario y contraseña.",
            modo_inicial="admin", empresa_inicial=slug, usuario_inicial=usuario,
        ), 400

    con = conectar_db()
    try:
        admin = con.execute("""
            SELECT a.id, a.password_hash, a.empresa_id, a.activo, e.activo
            FROM administradores a
            INNER JOIN empresas e ON e.id = a.empresa_id
            WHERE e.slug = ? COLLATE NOCASE
              AND (a.usuario = ? COLLATE NOCASE OR a.email = ? COLLATE NOCASE)
            LIMIT 1
        """, (slug, usuario, usuario)).fetchone()
    finally:
        con.close()

    if not admin or admin[3] != 1 or admin[4] != 1 or not check_password_hash(admin[1], password):
        current_app.logger.warning("Intento fallido de acceso administrativo unificado.")
        return render_template(
            "cuenta_login.html", mensaje_error="Empresa, usuario o contraseña incorrectos.",
            modo_inicial="admin", empresa_inicial=slug, usuario_inicial=usuario,
        ), 401

    # Una identidad administrativa nueva no hereda permisos ni sesión del terminal.
    session.clear()
    session["admin_id"] = admin[0]
    session["empresa_id"] = admin[2]
    session.permanent = True
    current_app.logger.info("Acceso administrativo unificado para empresa_id=%s.", admin[2])
    return redirect(url_for("admin.panel_admin"))


@cuenta_bp.route("/cuenta/empleado/opciones", methods=["POST"])
@limiter.limit("10 per minute")
def empleado_opciones():
    datos = request.get_json(silent=True) or {}
    email = normalizar_email(datos.get("email"))
    con = conectar_db()
    try:
        asegurar_estructura_cuentas_empleado(con)
        empresa_id = datos.get("empresa_id")
        if not isinstance(empresa_id, int) or isinstance(empresa_id, bool):
            return jsonify(ok=False, error="Selecciona una empresa válida."), 400
        cuenta = obtener_cuenta_por_email(con, email, empresa_id)
        if not cuenta or cuenta[4] != 1 or cuenta[6] != 1 or cuenta[7] != 1:
            return jsonify(ok=False, error="La cuenta de empleado no está disponible."), 403
        credenciales = con.execute("""
            SELECT credential_id FROM credenciales_webauthn
            WHERE empleado_id=? AND activo=1 ORDER BY id
        """, (cuenta[1],)).fetchall()
        permitidas = []
        for fila in credenciales:
            try:
                permitidas.append(PublicKeyCredentialDescriptor(id=base64url_to_bytes(fila[0])))
            except (TypeError, ValueError):
                continue
        if not permitidas:
            return jsonify(ok=False, error="Tu cuenta todavía no tiene una passkey activa. Pide a administración que configure tu acceso."), 409
        opciones = generate_authentication_options(
            rp_id=current_app.config["WEBAUTHN_RP_ID"],
            allow_credentials=permitidas,
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        token = secrets.token_urlsafe(32)
        ahora = datetime.now()
        con.execute("""
            INSERT INTO desafios_acceso_empleado(token, empleado_id, challenge, fecha_creacion, fecha_expiracion, usado)
            VALUES(?,?,?,?,?,0)
        """, (
            token, cuenta[1], bytes_to_base64url(opciones.challenge),
            ahora.strftime("%Y-%m-%d %H:%M:%S"),
            (ahora + timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M:%S"),
        ))
        con.commit()
        return jsonify(ok=True, token=token, publicKey=__import__('json').loads(options_to_json(opciones)))
    finally:
        con.close()


@cuenta_bp.route("/cuenta/empleado/verificar", methods=["POST"])
@limiter.limit("10 per minute")
def empleado_verificar():
    datos = request.get_json(silent=True) or {}
    token = str(datos.get("token", "")).strip()
    credencial = datos.get("credential")
    if not token or not isinstance(credencial, dict):
        return jsonify(ok=False, error="Faltan datos para verificar la passkey."), 400
    credential_id = str(credencial.get("id", "")).strip()
    con = conectar_db()
    try:
        asegurar_estructura_cuentas_empleado(con)
        desafio = con.execute("""
            SELECT d.id,d.empleado_id,d.challenge,d.fecha_expiracion,d.usado,
                   c.empresa_id,c.activo,e.activo,emp.activo
            FROM desafios_acceso_empleado d
            JOIN cuentas_empleado c ON c.empleado_id=d.empleado_id
            JOIN empleados e ON e.id=d.empleado_id AND e.empresa_id=c.empresa_id
            JOIN empresas emp ON emp.id=c.empresa_id
            WHERE d.token=? LIMIT 1
        """, (token,)).fetchone()
        if not desafio or desafio[4] == 1:
            return jsonify(ok=False, error="Este acceso ya no es válido."), 410
        try:
            expira = datetime.strptime(desafio[3], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            return jsonify(ok=False, error="El desafío no es válido."), 400
        if datetime.now() > expira:
            return jsonify(ok=False, error="La verificación ha caducado. Vuelve a intentarlo."), 410
        if desafio[6] != 1 or desafio[7] != 1 or desafio[8] != 1:
            return jsonify(ok=False, error="La cuenta no está activa."), 403
        guardada = con.execute("""
            SELECT id,credential_id,public_key,sign_count FROM credenciales_webauthn
            WHERE empleado_id=? AND credential_id=? AND activo=1 LIMIT 1
        """, (desafio[1], credential_id)).fetchone()
        if not guardada:
            return jsonify(ok=False, error="La passkey no pertenece a esta cuenta."), 403
        try:
            verificacion = verify_authentication_response(
                credential=credencial,
                expected_challenge=base64url_to_bytes(desafio[2]),
                expected_rp_id=current_app.config["WEBAUTHN_RP_ID"],
                expected_origin=current_app.config["WEBAUTHN_ORIGIN"],
                credential_public_key=base64url_to_bytes(guardada[2]),
                credential_current_sign_count=guardada[3],
                require_user_verification=True,
            )
        except Exception:
            return jsonify(ok=False, error="No se pudo verificar tu identidad con la passkey."), 400
        if not verificacion.user_verified:
            return jsonify(ok=False, error="El dispositivo no confirmó tu identidad."), 400
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        consumido = con.execute("UPDATE desafios_acceso_empleado SET usado=1 WHERE id=? AND usado=0", (desafio[0],))
        if consumido.rowcount != 1:
            con.rollback()
            return jsonify(ok=False, error="Este acceso ya ha sido utilizado."), 410
        con.execute("UPDATE credenciales_webauthn SET sign_count=?, ultimo_uso=? WHERE id=?", (verificacion.new_sign_count, ahora, guardada[0]))
        marcar_ultimo_acceso(con, desafio[1])
        con.commit()
        session.clear()
        session["empleado_id"] = desafio[1]
        session["empleado_empresa_id"] = desafio[5]
        session["empleado_autenticado_en"] = datetime.now().isoformat()
        session.permanent = True
        return jsonify(ok=True, redirect=url_for("empleado_portal.mi_area"))
    finally:
        con.close()


@cuenta_bp.route("/cuenta/salir", methods=["POST"])
def salir():
    session.clear()
    return redirect(url_for("cuenta.acceso"))


# Acceso por QR independiente de Bluetooth. El teléfono verifica una passkey
# existente; el navegador de escritorio conserva un secreto distinto al QR.
def _qr_db(con):
    con.execute("""CREATE TABLE IF NOT EXISTS acceso_qr_empleado (
        id TEXT PRIMARY KEY, empleado_id INTEGER NOT NULL, empresa_id INTEGER NOT NULL,
        secreto_hash TEXT NOT NULL, codigo TEXT NOT NULL, estado TEXT NOT NULL,
        creado TEXT NOT NULL, expira TEXT NOT NULL, challenge TEXT,
        aprobado TEXT
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_acceso_qr_expira ON acceso_qr_empleado(expira)")


def _qr_hash(secreto):
    return hashlib.sha256(secreto.encode("utf-8")).hexdigest()


def _qr_actual(con, identificador):
    return con.execute("""SELECT id,empleado_id,empresa_id,secreto_hash,codigo,estado,expira,challenge
        FROM acceso_qr_empleado WHERE id=? LIMIT 1""", (identificador,)).fetchone()


def _qr_valido(registro):
    return bool(registro and datetime.now() < datetime.strptime(registro[6], "%Y-%m-%d %H:%M:%S"))


@cuenta_bp.route("/cuenta/qr/crear", methods=["POST"])
@limiter.limit("5 per minute")
def qr_crear():
    datos = request.get_json(silent=True) or {}
    email = normalizar_email(datos.get("email"))
    empresa_id = datos.get("empresa_id")
    if not isinstance(empresa_id, int) or isinstance(empresa_id, bool):
        return jsonify(ok=False, error="Empresa inválida."), 400
    con = conectar_db()
    try:
        asegurar_estructura_cuentas_empleado(con)
        _qr_db(con)
        cuenta = obtener_cuenta_por_email(con, email, empresa_id)
        if not cuenta or any(cuenta[i] != 1 for i in (4, 6, 7)):
            return jsonify(ok=False, error="Cuenta no disponible."), 403
        existe = con.execute("SELECT 1 FROM credenciales_webauthn WHERE empleado_id=? AND activo=1 LIMIT 1", (cuenta[1],)).fetchone()
        if not existe:
            return jsonify(ok=False, error="Necesitas una passkey activa en el móvil."), 409
        identificador = secrets.token_urlsafe(32)
        secreto = secrets.token_urlsafe(32)
        codigo = f"{secrets.randbelow(1000000):06d}"
        ahora = datetime.now()
        expira = ahora + timedelta(minutes=3)
        # Una sola solicitud QR activa por sesión del navegador.
        anterior = session.get("qr_login")
        if isinstance(anterior, dict):
            con.execute("UPDATE acceso_qr_empleado SET estado='cancelado' WHERE id=? AND estado IN ('pendiente','aprobado')", (anterior.get("id"),))
        con.execute("""INSERT INTO acceso_qr_empleado
            (id,empleado_id,empresa_id,secreto_hash,codigo,estado,creado,expira)
            VALUES (?,?,?,?,?,'pendiente',?,?)""", (
            identificador, cuenta[1], empresa_id, _qr_hash(secreto), codigo,
            ahora.strftime("%Y-%m-%d %H:%M:%S"), expira.strftime("%Y-%m-%d %H:%M:%S")))
        con.commit()
        session["qr_login"] = {"id": identificador, "secret": secreto}
        url = url_for("cuenta.qr_movil", identificador=identificador, _external=True, _scheme="https")
        qr = qrcode.QRCode(box_size=5, border=3)
        qr.add_data(url)
        qr.make(fit=True)
        imagen = qr.make_image(fill_color="black", back_color="white")
        salida = io.BytesIO()
        imagen.save(salida, format="PNG")
        return jsonify(ok=True, qr="data:image/png;base64," + base64.b64encode(salida.getvalue()).decode(), codigo=codigo, expira_segundos=180)
    finally:
        con.close()


@cuenta_bp.route("/cuenta/qr/estado", methods=["POST"])
@limiter.limit("40 per minute")
def qr_estado():
    sesion = session.get("qr_login")
    if not isinstance(sesion, dict):
        return jsonify(ok=False, error="Inicia una nueva solicitud QR."), 410
    con = conectar_db()
    try:
        _qr_db(con)
        registro = _qr_actual(con, sesion.get("id"))
        if not registro or not secrets.compare_digest(registro[3], _qr_hash(sesion.get("secret", ""))):
            return jsonify(ok=False, error="Solicitud no válida."), 403
        if not _qr_valido(registro):
            session.pop("qr_login", None)
            return jsonify(ok=True, estado="caducado")
        if registro[5] == "aprobado":
            # Consumir la autorización atómicamente y revalidar la cuenta.
            valido = con.execute("""SELECT 1 FROM cuentas_empleado c
                JOIN empleados e ON e.id=c.empleado_id AND e.empresa_id=c.empresa_id
                JOIN empresas emp ON emp.id=c.empresa_id
                WHERE c.empleado_id=? AND c.empresa_id=? AND c.activo=1 AND e.activo=1 AND emp.activo=1""", (registro[1], registro[2])).fetchone()
            if not valido:
                return jsonify(ok=False, error="La cuenta ya no está activa."), 403
            actualizado = con.execute("UPDATE acceso_qr_empleado SET estado='consumido' WHERE id=? AND estado='aprobado'", (registro[0],))
            if actualizado.rowcount != 1:
                con.rollback()
                return jsonify(ok=False, error="Solicitud ya utilizada."), 409
            marcar_ultimo_acceso(con, registro[1])
            con.commit()
            session.clear()
            session["empleado_id"] = registro[1]
            session["empleado_empresa_id"] = registro[2]
            session["empleado_autenticado_en"] = datetime.now().isoformat()
            session.permanent = True
            return jsonify(ok=True, estado="completado", redirect=url_for("empleado_portal.mi_area"))
        return jsonify(ok=True, estado=registro[5])
    finally:
        con.close()


@cuenta_bp.route("/cuenta/qr/m/<identificador>", methods=["GET"])
def qr_movil(identificador):
    con = conectar_db()
    try:
        _qr_db(con)
        registro = _qr_actual(con, identificador)
        disponible = bool(_qr_valido(registro) and registro[5] == "pendiente")
        return render_template("cuenta_qr_movil.html", identificador=identificador if disponible else "",
                               codigo=registro[4] if disponible else "", disponible=disponible)
    finally:
        con.close()


@cuenta_bp.route("/cuenta/qr/m/<identificador>/opciones", methods=["POST"])
@limiter.limit("10 per minute")
def qr_movil_opciones(identificador):
    con = conectar_db()
    try:
        _qr_db(con)
        registro = _qr_actual(con, identificador)
        if not _qr_valido(registro) or registro[5] != "pendiente":
            return jsonify(ok=False, error="El QR ha caducado o ya se ha utilizado."), 410
        credenciales = con.execute("SELECT credential_id FROM credenciales_webauthn WHERE empleado_id=? AND activo=1", (registro[1],)).fetchall()
        permitidas = []
        for fila in credenciales:
            try:
                permitidas.append(PublicKeyCredentialDescriptor(id=base64url_to_bytes(fila[0])))
            except (TypeError, ValueError):
                continue
        if not permitidas:
            return jsonify(ok=False, error="No hay passkeys activas."), 409
        opciones = generate_authentication_options(
            rp_id=current_app.config["WEBAUTHN_RP_ID"], allow_credentials=permitidas,
            user_verification=UserVerificationRequirement.REQUIRED)
        con.execute("UPDATE acceso_qr_empleado SET challenge=? WHERE id=? AND estado='pendiente'", (bytes_to_base64url(opciones.challenge), identificador))
        con.commit()
        return jsonify(ok=True, publicKey=__import__('json').loads(options_to_json(opciones)))
    finally:
        con.close()


@cuenta_bp.route("/cuenta/qr/m/<identificador>/aprobar", methods=["POST"])
@limiter.limit("10 per minute")
def qr_movil_aprobar(identificador):
    datos = request.get_json(silent=True) or {}
    credencial = datos.get("credential")
    if not isinstance(credencial, dict):
        return jsonify(ok=False, error="Falta la verificación de identidad."), 400
    con = conectar_db()
    try:
        _qr_db(con)
        registro = _qr_actual(con, identificador)
        if not _qr_valido(registro) or registro[5] != "pendiente" or not registro[7]:
            return jsonify(ok=False, error="Solicitud no disponible."), 410
        guardada = con.execute("""SELECT id,public_key,sign_count FROM credenciales_webauthn
            WHERE empleado_id=? AND credential_id=? AND activo=1 LIMIT 1""", (registro[1], str(credencial.get("id", "")))).fetchone()
        if not guardada:
            return jsonify(ok=False, error="Passkey no autorizada."), 403
        try:
            verificacion = verify_authentication_response(
                credential=credencial, expected_challenge=base64url_to_bytes(registro[7]),
                expected_rp_id=current_app.config["WEBAUTHN_RP_ID"],
                expected_origin=current_app.config["WEBAUTHN_ORIGIN"],
                credential_public_key=base64url_to_bytes(guardada[1]),
                credential_current_sign_count=guardada[2], require_user_verification=True)
        except Exception:
            return jsonify(ok=False, error="No se pudo verificar la passkey."), 400
        if not verificacion.user_verified:
            return jsonify(ok=False, error="Identidad no verificada."), 403
        actualizado = con.execute("UPDATE acceso_qr_empleado SET estado='aprobado',challenge=NULL,aprobado=? WHERE id=? AND estado='pendiente' AND challenge=?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), identificador, registro[7]))
        if actualizado.rowcount != 1:
            con.rollback()
            return jsonify(ok=False, error="Solicitud ya utilizada."), 409
        con.execute("UPDATE credenciales_webauthn SET sign_count=?,ultimo_uso=? WHERE id=?", (verificacion.new_sign_count, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), guardada[0]))
        con.commit()
        return jsonify(ok=True)
    finally:
        con.close()
