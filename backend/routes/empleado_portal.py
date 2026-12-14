from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from datetime import datetime, timedelta
import base64

from backend.database import conectar_db
from backend.services.ausencias_service import asegurar_estructura_ausencias
from backend.services.documentos_service import CATEGORIAS, asegurar_estructura_documentos, listar_documentos_empleado, obtener_acceso_por_token
from backend.services.horarios_service import DIAS, asegurar_estructura_horarios

empleado_portal_bp = Blueprint("empleado_portal", __name__)


def _cargar_portal(con, empresa_id, empleado_id):
    empleado = con.execute(
        "SELECT id,nombre,activo FROM empleados WHERE id=? AND empresa_id=?",
        (empleado_id, empresa_id),
    ).fetchone()
    empresa = con.execute(
        "SELECT id,nombre_comercial,nombre,slug,activo FROM empresas WHERE id=?",
        (empresa_id,),
    ).fetchone()
    if not empleado or empleado[2] != 1 or not empresa or empresa[4] != 1:
        return None
    ultimo = con.execute("SELECT tipo,modalidad,fecha_hora FROM fichajes WHERE empleado_id=? ORDER BY id DESC LIMIT 1", (empleado_id,)).fetchone()
    fichajes = con.execute("SELECT tipo,fecha,hora,modalidad,metodo_autenticacion,origen_fichaje FROM fichajes WHERE empleado_id=? ORDER BY id DESC LIMIT 12", (empleado_id,)).fetchall()
    asegurar_estructura_horarios(con)
    horarios_raw = con.execute("SELECT dia_semana,activo,hora_inicio,hora_fin,descanso_minutos,hora_inicio_2,hora_fin_2 FROM horarios_empleado WHERE empresa_id=? AND empleado_id=? ORDER BY dia_semana", (empresa_id, empleado_id)).fetchall()
    mapa = {f[0]: f for f in horarios_raw}
    horarios = []  
    for numero, nombre in DIAS:
        f = mapa.get(numero)
        horarios.append({"dia": nombre, "activo": bool(f[1]) if f else False, "inicio": f[2] if f else None, "fin": f[3] if f else None, "descanso": f[4] if f else 0, "inicio2": f[5] if f else None, "fin2": f[6] if f else None})
    asegurar_estructura_ausencias(con)
    ausencias = con.execute("SELECT tipo,fecha_inicio,fecha_fin,estado,motivo,observaciones FROM ausencias WHERE empresa_id=? AND empleado_id=? ORDER BY fecha_inicio DESC,id DESC LIMIT 12", (empresa_id, empleado_id)).fetchall()
    asegurar_estructura_documentos(con)
    documentos = listar_documentos_empleado(con, empresa_id, empleado_id)
    passkeys = con.execute("SELECT COUNT(*) FROM credenciales_webauthn WHERE empleado_id=? AND activo=1", (empleado_id,)).fetchone()[0]
    from backend.services.descansos_service import asegurar
    asegurar(con)
    descanso = con.execute("SELECT id FROM descansos WHERE empresa_id=? AND empleado_id=? AND fin IS NULL", (empresa_id, empleado_id)).fetchone()
    return {"descanso": descanso, "empleado": empleado, "empresa": empresa, "ultimo": ultimo, "fichajes": fichajes, "horarios": horarios, "ausencias": ausencias, "documentos": documentos, "passkeys": passkeys}


def _render_area(empresa_id, empleado_id):
    con = conectar_db()
    try:
        datos = _cargar_portal(con, empresa_id, empleado_id)
        if not datos:
            abort(404)
        con.commit()
    finally:
        con.close()
    return render_template(
        "empleado_portal.html",
        empleado_id=empleado_id,
        empleado_nombre=datos["empleado"][1],
        empresa=datos["empresa"],
        ultimo=datos["ultimo"], fichajes=datos["fichajes"], horarios=datos["horarios"],
        ausencias=datos["ausencias"], documentos=datos["documentos"], categorias=CATEGORIAS,
        passkeys=datos["passkeys"], descanso=datos["descanso"],
    )


@empleado_portal_bp.route("/mi-area")
def mi_area():
    empleado_id = session.get("empleado_id")
    empresa_id = session.get("empleado_empresa_id")
    if not empleado_id or not empresa_id:
        return redirect(url_for("cuenta.acceso"))
    return _render_area(empresa_id, empleado_id)


@empleado_portal_bp.route("/empleado/<token>")
def portal(token):
    """Compatibilidad temporal: valida el enlace antiguo y lo convierte en sesión."""
    con = conectar_db()
    try:
        acceso = obtener_acceso_por_token(con, token)
    finally:
        con.close()
    if not acceso or not acceso[4]:
        abort(404)
    session["empleado_id"] = acceso[2]
    session["empleado_empresa_id"] = acceso[1]
    session.permanent = True
    return redirect(url_for("empleado_portal.mi_area"))


@empleado_portal_bp.route("/mi-area/fichar", methods=["POST"])
def fichar_sesion():
    """Fichaje exclusivo del portal personal tras autenticación reciente.

    No altera el flujo WebAuthn obligatorio de terminales compartidos.
    """
    empleado_id = session.get("empleado_id")
    empresa_id = session.get("empleado_empresa_id")
    autenticado = session.get("empleado_autenticado_en")
    destino = url_for("empleado_portal.mi_area")
    if not empleado_id or not empresa_id:
        return redirect(url_for("cuenta.acceso"))
    try:
        fecha_auth = datetime.fromisoformat(autenticado)
    except (TypeError, ValueError):
        fecha_auth = None
    if not fecha_auth or not timedelta(0) <= datetime.now() - fecha_auth <= timedelta(hours=2):
        session.pop("empleado_autenticado_en", None)
        session.pop("empleado_id", None)
        session.pop("empleado_empresa_id", None)
        flash("Vuelve a identificarte para fichar de forma segura.", "error")
        return redirect(url_for("cuenta.acceso"))

    accion = request.form.get("descanso")
    if accion is not None:
        from backend.services.descansos_service import registrar
        con = conectar_db()
        try:
            con.execute("BEGIN IMMEDIATE")
            if not con.execute("SELECT 1 FROM cuentas_empleado WHERE empleado_id=? AND empresa_id=? AND activo=1", (empleado_id, empresa_id)).fetchone():
                raise ValueError("Cuenta no activa.")
            registrar(con, empresa_id, empleado_id, accion)
            con.commit()
            flash("Descanso registrado correctamente.", "exito")
        except ValueError as exc:
            con.rollback()
            flash(str(exc), "error")
        finally:
            con.close()
        return redirect(destino)
    tipo = request.form.get("tipo", "")
    modalidad = request.form.get("modalidad", "")
    firma = request.form.get("firma", "")
    if tipo not in ("entrada", "salida"):
        flash("Tipo de fichaje no válido.", "error")
        return redirect(destino)
    if tipo == "entrada" and modalidad not in ("presencial", "teletrabajo"):
        flash("Selecciona una modalidad válida.", "error")
        return redirect(destino)
    if not firma.startswith("data:image/png;base64,") or len(firma) > 300000:
        flash("Debes firmar antes de fichar.", "error")
        return redirect(destino)
    try:
        imagen = base64.b64decode(firma.split(",", 1)[1], validate=True)
        if len(imagen) < 100 or not imagen.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Firma no válida")
    except (ValueError, base64.binascii.Error):
        flash("La firma no es válida.", "error")
        return redirect(destino)

    con = conectar_db()
    try:
        con.execute("BEGIN IMMEDIATE")
        empleado = con.execute("""
            SELECT e.id, e.nombre FROM empleados e
            JOIN empresas emp ON emp.id=e.empresa_id
            JOIN cuentas_empleado c ON c.empleado_id=e.id AND c.empresa_id=e.empresa_id
            WHERE e.id=? AND e.empresa_id=? AND e.activo=1 AND emp.activo=1
              AND c.activo=1 LIMIT 1
        """, (empleado_id, empresa_id)).fetchone()
        if not empleado:
            con.rollback()
            flash("La cuenta de empleado no está activa.", "error")
            return redirect(destino)
        ultimo = con.execute("SELECT tipo,modalidad FROM fichajes WHERE empleado_id=? ORDER BY id DESC LIMIT 1", (empleado_id,)).fetchone()
        if (not ultimo and tipo == "salida") or (ultimo and ultimo[0] == tipo):
            con.rollback()
            flash("No corresponde registrar otra " + tipo + " en este momento.", "error")
            return redirect(destino)
        if tipo == "salida":
            modalidad = ultimo[1]
        ahora = datetime.now()
        con.execute("""INSERT INTO fichajes
            (empleado_id,tipo,fecha,hora,firma,fecha_hora,modalidad,metodo_autenticacion,origen_fichaje,credencial_verificada)
            VALUES (?,?,?,?,?,?,?,?,?,?)""", (
            empleado_id, tipo, ahora.strftime("%d/%m/%Y"), ahora.strftime("%H:%M:%S"),
            firma, ahora.strftime("%Y-%m-%d %H:%M:%S"), modalidad,
            "sesion_passkey", "dispositivo_personal", 1,
        ))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    flash("Fichaje de " + tipo + " registrado correctamente.", "exito")
    return redirect(destino)
