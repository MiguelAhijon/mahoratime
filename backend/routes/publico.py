import os
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from backend.database import conectar_db
from backend.extensions import limiter
from backend.services.aprovisionamiento_service import aprovisionar_registro_pagado
from backend.services.codigos_email_service import crear_codigo_verificacion, verificar_codigo_registro
from backend.services.email_service import enviar_email
from backend.services.plan_service import obtener_planes_publicos
from backend.services.registro_service import (
    crear_registro_empresa,
    marcar_email_verificado,
    marcar_en_checkout,
    obtener_registro_por_checkout_token,
)

publico_bp = Blueprint("publico", __name__)


def obtener_plan_publico_por_codigo(conexion, codigo):
    codigo = (codigo or "").strip().lower()
    if not codigo:
        return None
    return conexion.execute("""
        SELECT id, nombre, codigo, descripcion, precio_mensual_centimos,
               precio_anual_centimos, limite_empleados, activo,
               visible_publicamente, orden, fecha_alta, fecha_actualizacion
        FROM planes
        WHERE codigo = ? AND activo = 1 AND visible_publicamente = 1
        LIMIT 1
    """, (codigo,)).fetchone()


def _modo_pago_simulado_activo():
    return os.environ.get("PAYMENT_MODE", "simulated").strip().lower() == "simulated" and os.environ.get("APP_ENV", "development").strip().lower() != "production"


@publico_bp.route("/mahora-web")
def landing():
    conexion = conectar_db()
    try:
        planes = obtener_planes_publicos(conexion)
    finally:
        conexion.close()
    return render_template("publico/landing.html", planes=planes)


@publico_bp.route("/precios")
def precios():
    conexion = conectar_db()
    try:
        planes = obtener_planes_publicos(conexion)
    finally:
        conexion.close()
    return render_template("publico/precios.html", planes=planes)


@publico_bp.route("/registro/<codigo_plan>", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def registro(codigo_plan):
    conexion = conectar_db()
    try:
        plan = obtener_plan_publico_por_codigo(conexion, codigo_plan)
    finally:
        conexion.close()
    if plan is None:
        abort(404)

    formulario = {
        "nombre_responsable": "", "apellidos_responsable": "", "email": "",
        "telefono": "", "nombre_comercial": "", "razon_social": "", "cif": "",
        "pais": "ES", "zona_horaria": "Europe/Madrid", "empleados_estimados": "",
        "admin_email": "", "admin_usuario": "", "periodicidad": "mensual",
    }
    mensaje_error = None

    if request.method == "POST":
        formulario = {
            "nombre_responsable": request.form.get("nombre_responsable", "").strip(),
            "apellidos_responsable": request.form.get("apellidos_responsable", "").strip(),
            "email": request.form.get("email", "").strip(),
            "telefono": request.form.get("telefono", "").strip(),
            "nombre_comercial": request.form.get("nombre_comercial", "").strip(),
            "razon_social": request.form.get("razon_social", "").strip(),
            "cif": request.form.get("cif", "").strip(),
            "pais": "ES", "zona_horaria": "Europe/Madrid",
            "empleados_estimados": request.form.get("empleados_estimados", "").strip(),
            "admin_email": request.form.get("admin_email", "").strip(),
            "admin_usuario": request.form.get("admin_usuario", "").strip(),
            "periodicidad": request.form.get("periodicidad", "mensual").strip(),
        }
        try:
            empleados_estimados = int(formulario["empleados_estimados"]) if formulario["empleados_estimados"] else None
            conexion = conectar_db()
            try:
                registro_id = crear_registro_empresa(
                    conexion, plan[0], formulario["nombre_responsable"], formulario["apellidos_responsable"],
                    formulario["email"], formulario["telefono"], formulario["nombre_comercial"],
                    formulario["razon_social"], formulario["cif"], "ES", "Europe/Madrid", empleados_estimados,
                    admin_email=formulario["admin_email"], admin_usuario=formulario["admin_usuario"],
                    admin_password=request.form.get("admin_password", ""), periodicidad=formulario["periodicidad"],
                )
                token, codigo = crear_codigo_verificacion(conexion, registro_id)
                conexion.commit()
            except Exception:
                conexion.rollback()
                raise
            finally:
                conexion.close()

            enviar_email(
                formulario["admin_email"],
                "Tu código de verificación de MAHORATIME",
                f"Tu código de verificación es: {codigo}\n\nCaduca en 10 minutos. Si no has iniciado este registro, ignora este mensaje.",
            )
            return redirect(url_for("publico.verificar_registro", token=token))
        except ValueError as exc:
            mensaje_error = str(exc)
        except Exception:
            current_app.logger.exception("No se pudo iniciar el registro de empresa.")
            mensaje_error = "No hemos podido iniciar la contratación. Inténtalo de nuevo."

    return render_template("publico/registro.html", plan=plan, formulario=formulario, mensaje_error=mensaje_error)


@publico_bp.route("/registro/verificar/<token>", methods=["GET", "POST"])
@limiter.limit("8 per minute", methods=["POST"])
def verificar_registro(token):
    mensaje_error = None
    checkout_token = None
    if request.method == "POST":
        conexion = conectar_db()
        try:
            registro_id = verificar_codigo_registro(conexion, token, request.form.get("codigo", ""))
            if registro_id is None:
                abort(404)
            marcar_email_verificado(conexion, registro_id)
            checkout_token = conexion.execute("SELECT checkout_token FROM registros_empresa WHERE id=?", (registro_id,)).fetchone()[0]
            conexion.commit()
        except ValueError as exc:
            conexion.commit()
            mensaje_error = str(exc)
        finally:
            conexion.close()
        if mensaje_error is None:
            return redirect(url_for("publico.checkout", token=checkout_token))
    return render_template("publico/verificar_email.html", mensaje_error=mensaje_error)


@publico_bp.route("/checkout/<token>", methods=["GET", "POST"])
@limiter.limit("6 per minute", methods=["POST"])
def checkout(token):
    conexion = conectar_db()
    try:
        registro = obtener_registro_por_checkout_token(conexion, token)
    finally:
        conexion.close()
    if registro is None or not registro[15]:
        abort(404)
    if registro[14] is not None:
        return render_template("publico/activacion_completada.html", registro=registro)

    precio_centimos = registro[21] if registro[13] == "anual" else registro[20]
    if request.method == "POST":
        if not _modo_pago_simulado_activo():
            abort(404)
        conexion = conectar_db()
        try:
            registro_actual = obtener_registro_por_checkout_token(conexion, token)
            if registro_actual is None or not registro_actual[15]:
                abort(404)
            marcar_en_checkout(conexion, registro_actual[0])
            empresa_id = aprovisionar_registro_pagado(
                conexion,
                registro_actual[0],
                proveedor_pago="simulado-desarrollo",
                referencia_proveedor=f"SIM-{registro_actual[0]}",
            )
            conexion.commit()
        except ValueError as exc:
            conexion.rollback()
            flash(str(exc), "error")
            return redirect(url_for("publico.checkout", token=token))
        except Exception:
            conexion.rollback()
            raise
        finally:
            conexion.close()

        try:
            enviar_email(
                registro[11],
                "Tu empresa ya está activa en MAHORATIME",
                f"{registro[6]} ya está activa en MAHORATIME.\n\nPuedes entrar desde /acceso con el correo {registro[11]} y la contraseña que elegiste durante el alta.\n\nPor seguridad, nunca enviamos tu contraseña por correo.",
            )
        except Exception:
            current_app.logger.exception("Empresa activada, pero falló el correo de bienvenida. empresa_id=%s", empresa_id)

        return redirect(url_for("publico.activacion_completada", token=token))

    return render_template(
        "publico/checkout.html",
        registro=registro,
        precio_centimos=precio_centimos,
        pago_simulado=_modo_pago_simulado_activo(),
    )


@publico_bp.route("/checkout/<token>/completado")
def activacion_completada(token):
    conexion = conectar_db()
    try:
        registro = obtener_registro_por_checkout_token(conexion, token)
    finally:
        conexion.close()
    if registro is None or registro[14] is None:
        abort(404)
    return render_template("publico/activacion_completada.html", registro=registro)
