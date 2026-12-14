import time

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)

from backend.database import conectar_db
from backend.extensions import limiter
from backend.services.codigos_email_service import (
    crear_codigo_recuperacion,
    verificar_codigo_recuperacion,
    obtener_recuperacion_verificada,
)
from backend.services.email_service import enviar_email


auth_bp = Blueprint(
    "auth",
    __name__,
)


# ==================================================
# CONFIGURACIÓN DE INTENTOS DE LOGIN
# ==================================================

MAX_INTENTOS_LOGIN = 5
VENTANA_INTENTOS_SEGUNDOS = 60


# ==================================================
# GESTIÓN DE SESIÓN
# ==================================================

def _guardar_terminal_actual():
    """
    Conserva la identidad del terminal compartido antes de limpiar
    datos de autenticación administrativa.
    """
    return {
        "terminal_id": session.get("terminal_id"),
        "terminal_empresa_id": session.get("terminal_empresa_id"),
    }


def _restaurar_terminal_actual(terminal):
    """
    Restaura únicamente una autorización de terminal completa.
    """
    terminal_id = terminal.get("terminal_id")
    terminal_empresa_id = terminal.get("terminal_empresa_id")

    if terminal_id and terminal_empresa_id:
        session["terminal_id"] = terminal_id
        session["terminal_empresa_id"] = terminal_empresa_id


def _limpiar_sesion_preservando_terminal():
    """
    Limpia la sesión de Flask sin destruir el emparejamiento
    del navegador con su terminal.
    """
    terminal = _guardar_terminal_actual()

    session.clear()

    _restaurar_terminal_actual(terminal)


def _obtener_slug_terminal_actual():
    """
    Devuelve el slug de la empresa del terminal autorizado en este
    navegador. Si el terminal ya no existe, está inactivo o no
    pertenece a una empresa activa, devuelve None.
    """
    terminal_id = session.get("terminal_id")
    terminal_empresa_id = session.get("terminal_empresa_id")

    if not terminal_id or not terminal_empresa_id:
        return None

    conexion = conectar_db()

    try:
        terminal = conexion.execute(
            """
            SELECT
                e.slug
            FROM terminales t
            INNER JOIN empresas e
                ON e.id = t.empresa_id
            WHERE t.id = ?
              AND t.empresa_id = ?
              AND t.activo = 1
              AND e.activo = 1
            LIMIT 1
            """,
            (
                terminal_id,
                terminal_empresa_id,
            ),
        ).fetchone()

    finally:
        conexion.close()

    if terminal is None:
        return None

    return terminal[0]


# ==================================================
# INICIO DE SESIÓN
# ==================================================

@auth_bp.route(
    "/admin/login",
    methods=["GET", "POST"],
)
def login_admin():
    """Compatibilidad: el acceso administrativo se realiza desde /cuenta."""
    return redirect(url_for("cuenta.acceso"), code=303)


# ==================================================
# ==================================================
# CERRAR SESIÓN
# ==================================================

@auth_bp.route(
    "/admin/logout",
    methods=["POST"],
)
def logout_admin():

    habia_sesion = bool(
        session.get("admin_id")
    )

    # Cerramos únicamente la parte administrativa de la sesión.
    # El emparejamiento del terminal se conserva.
    _limpiar_sesion_preservando_terminal()

    if habia_sesion:

        current_app.logger.info(
            "Sesión de administrador cerrada."
        )

    # El cierre de sesión siempre vuelve al selector unificado.
    # El terminal, si estaba autorizado, permanece emparejado.
    return redirect(url_for("cuenta.acceso"))


# ==================================================
# CAMBIAR CONTRASEÑA
# ==================================================

@auth_bp.route(
    "/admin/cambiar-password",
    methods=["GET", "POST"],
)
def cambiar_password():

    # Solo un administrador autenticado
    # puede acceder a esta página.
    admin_id = session.get(
        "admin_id"
    )

    empresa_id = session.get(
        "empresa_id"
    )

    if not admin_id or not empresa_id:

        _limpiar_sesion_preservando_terminal()

        return redirect(
            url_for(
                "auth.login_admin"
            )
        )

    if request.method == "POST":

        password_actual = request.form.get(
            "password_actual",
            "",
        )

        password_nueva = request.form.get(
            "password_nueva",
            "",
        )

        password_confirmacion = request.form.get(
            "password_confirmacion",
            "",
        )

        # ------------------------------------------
        # OBTENER ADMINISTRADOR
        # ------------------------------------------

        conexion = conectar_db()

        administrador = conexion.execute(
            """
            SELECT
                id,
                usuario,
                password_hash,
                empresa_id
            FROM administradores
            WHERE id = ?
              AND empresa_id = ?
            """,
            (
                admin_id,
                empresa_id,
            ),
        ).fetchone()

        if not administrador:

            conexion.close()
            _limpiar_sesion_preservando_terminal()

            current_app.logger.warning(
                "Se detectó una sesión asociada "
                "a un administrador inexistente "
                "o perteneciente a otra empresa."
            )

            return redirect(
                url_for(
                    "auth.login_admin"
                )
            )

        # ------------------------------------------
        # VALIDAR CONTRASEÑA ACTUAL
        # ------------------------------------------

        if not check_password_hash(
            administrador[2],
            password_actual,
        ):

            conexion.close()

            current_app.logger.warning(
                "Intento fallido de cambio "
                "de contraseña: contraseña "
                "actual incorrecta."
            )

            flash(
                "La contraseña actual no es correcta.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # VALIDAR COINCIDENCIA
        # ------------------------------------------

        if (
            password_nueva
            != password_confirmacion
        ):

            conexion.close()

            flash(
                "Las nuevas contraseñas no coinciden.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # VALIDAR LONGITUD
        # ------------------------------------------

        if len(password_nueva) < 10:

            conexion.close()

            flash(
                "La nueva contraseña debe tener "
                "al menos 10 caracteres.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # VALIDAR MAYÚSCULA
        # ------------------------------------------

        if not any(
            caracter.isupper()
            for caracter
            in password_nueva
        ):

            conexion.close()

            flash(
                "La nueva contraseña debe contener "
                "al menos una letra mayúscula.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # VALIDAR MINÚSCULA
        # ------------------------------------------

        if not any(
            caracter.islower()
            for caracter
            in password_nueva
        ):

            conexion.close()

            flash(
                "La nueva contraseña debe contener "
                "al menos una letra minúscula.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # VALIDAR NÚMERO
        # ------------------------------------------

        if not any(
            caracter.isdigit()
            for caracter
            in password_nueva
        ):

            conexion.close()

            flash(
                "La nueva contraseña debe contener "
                "al menos un número.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # IMPEDIR REUTILIZAR LA ACTUAL
        # ------------------------------------------

        if (
            password_nueva
            == password_actual
        ):

            conexion.close()

            flash(
                "La nueva contraseña debe ser diferente "
                "de la contraseña actual.",
                "error",
            )

            return redirect(
                url_for(
                    "auth.cambiar_password"
                )
            )

        # ------------------------------------------
        # GENERAR Y GUARDAR NUEVO HASH
        # ------------------------------------------

        nuevo_hash = generate_password_hash(
            password_nueva
        )

        conexion.execute(
            """
            UPDATE administradores
            SET password_hash = ?
            WHERE id = ?
              AND empresa_id = ?
            """,
            (
                nuevo_hash,
                admin_id,
                empresa_id,
            ),
        )

        conexion.commit()
        conexion.close()

        current_app.logger.info(
            "Contraseña de administrador "
            "modificada correctamente."
        )

        # Cerramos la sesión para obligar al
        # administrador a autenticarse de nuevo.
        _limpiar_sesion_preservando_terminal()

        flash(
            "Contraseña actualizada correctamente. "
            "Inicia sesión de nuevo.",
            "success",
        )

        return redirect(
            url_for(
                "auth.login_admin"
            )
        )

    return render_template(
        "cambiar_password.html"
    )

# ==================================================
# RECUPERACIÓN DE CONTRASEÑA DEL ADMINISTRADOR
# Independiente de cualquier terminal.
# ==================================================

@auth_bp.route("/admin/recuperar-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def recuperar_password():
    mensaje = None
    if request.method == "POST":
        slug = request.form.get("empresa", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        # No diferenciamos públicamente entre cuenta inexistente y existente.
        mensaje = (
            "Si los datos corresponden a una cuenta activa, recibirás "
            "un correo con las instrucciones de recuperación."
        )
        if slug and email:
            conexion = conectar_db()
            token = codigo = None
            try:
                admin = conexion.execute(
                    """
                    SELECT a.id
                    FROM administradores a
                    JOIN empresas e ON e.id = a.empresa_id
                    WHERE e.slug = ? AND e.activo = 1
                      AND a.email = ? COLLATE NOCASE AND a.activo = 1
                    LIMIT 1
                    """,
                    (slug, email),
                ).fetchone()
                if admin is not None:
                    empresa = conexion.execute(
                        "SELECT id FROM empresas WHERE slug = ? AND activo = 1 LIMIT 1",
                        (slug,),
                    ).fetchone()
                    token, codigo = crear_codigo_recuperacion(
                        conexion, admin[0], empresa[0]
                    )
                conexion.commit()
            finally:
                conexion.close()

            if token and codigo:
                enlace = url_for(
                    "auth.verificar_recuperacion", token=token, _external=True
                )
                try:
                    enviar_email(
                        email,
                        "Recuperación de acceso a MAHORATIME",
                        "Has solicitado recuperar tu contraseña.\n\n"
                        f"Abre este enlace: {enlace}\n"
                        f"Código de verificación: {codigo}\n\n"
                        "El código caduca en 10 minutos y solo puede usarse una vez. "
                        "Si no lo has solicitado, ignora este mensaje.",
                    )
                except Exception:
                    current_app.logger.exception(
                        "No se pudo enviar un correo de recuperación."
                    )
    return render_template("recuperar_password.html", mensaje=mensaje)


@auth_bp.route("/admin/recuperar-password/<token>", methods=["GET", "POST"])
@limiter.limit("8 per minute", methods=["POST"])
def verificar_recuperacion(token):
    mensaje_error = None
    if request.method == "POST":
        conexion = conectar_db()
        try:
            try:
                resultado = verificar_codigo_recuperacion(
                    conexion, token, request.form.get("codigo", "")
                )
            except ValueError:
                resultado = None
            conexion.commit()
        finally:
            conexion.close()
        if resultado is not None:
            return redirect(
                url_for("auth.nueva_password_recuperacion", token=token)
            )
        mensaje_error = "Código incorrecto, caducado o sin intentos disponibles."
    return render_template(
        "verificar_recuperacion.html", mensaje_error=mensaje_error
    )


@auth_bp.route("/admin/recuperar-password/<token>/nueva", methods=["GET", "POST"])
@limiter.limit("8 per minute", methods=["POST"])
def nueva_password_recuperacion(token):
    conexion = conectar_db()
    try:
        recuperacion = obtener_recuperacion_verificada(conexion, token)
    finally:
        conexion.close()
    if recuperacion is None:
        abort(404)

    mensaje_error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        repetir = request.form.get("repetir_password", "")
        if len(password) < 10:
            mensaje_error = "La contraseña debe tener al menos 10 caracteres."
        elif password != repetir:
            mensaje_error = "Las contraseñas no coinciden."
        elif not any(c.isupper() for c in password) or not any(c.islower() for c in password) or not any(c.isdigit() for c in password):
            mensaje_error = "Incluye al menos una mayúscula, una minúscula y un número."
        else:
            conexion = conectar_db()
            try:
                # La recuperación identifica al administrador y su empresa;
                # no se acepta un empresa_id enviado por el navegador.
                recuperacion = obtener_recuperacion_verificada(conexion, token)
                if recuperacion is None:
                    abort(404)
                recuperacion_id, admin_id, empresa_id = recuperacion[:3]
                administrador = conexion.execute(
                    """
                    SELECT a.password_hash
                    FROM administradores a
                    JOIN empresas e ON e.id = a.empresa_id
                    WHERE a.id = ? AND a.empresa_id = ?
                      AND a.activo = 1 AND e.activo = 1
                    LIMIT 1
                    """,
                    (admin_id, empresa_id),
                ).fetchone()
                if administrador is None:
                    abort(404)
                if check_password_hash(administrador[0], password):
                    mensaje_error = (
                        "La nueva contraseña debe ser diferente de la actual."
                    )
                else:
                    conexion.execute(
                        """
                        UPDATE administradores SET password_hash = ?
                        WHERE id = ? AND empresa_id = ? AND activo = 1
                        """,
                        (generate_password_hash(password), admin_id, empresa_id),
                    )
                    conexion.execute(
                        "UPDATE recuperaciones_admin SET usado = 1 WHERE id = ?",
                        (recuperacion_id,),
                    )
                    conexion.commit()
            finally:
                conexion.close()
            if mensaje_error is None:
                flash("Contraseña actualizada. Ya puedes iniciar sesión.", "success")
                return redirect(url_for("cuenta.acceso"))

    return render_template("nueva_password.html", mensaje_error=mensaje_error)
