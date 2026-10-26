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
@limiter.limit(
    "5 per minute",
    methods=["POST"],
)
def login_admin():

    # Si ya existe una sesión de administrador,
    # lo enviamos directamente al panel.
    if (
        session.get("admin_id")
        and session.get("empresa_id")
    ):
        return redirect(
            url_for(
                "admin.panel_admin"
            )
        )

    mensaje_error = None

    if request.method == "POST":

        usuario = request.form.get(
            "usuario",
            "",
        ).strip()

        empresa_terminal_id = session.get("terminal_empresa_id")

        password = request.form.get(
            "password",
            "",
        )

        # ------------------------------------------
        # CONTROL DEL CONTADOR VISUAL
        # ------------------------------------------

        ahora = time.time()

        inicio_ventana = session.get(
            "inicio_intentos_login"
        )

        # Si no existe una ventana anterior o ya
        # ha pasado un minuto, reiniciamos el contador.
        if (
            inicio_ventana is None
            or ahora - inicio_ventana
            >= VENTANA_INTENTOS_SEGUNDOS
        ):
            session[
                "inicio_intentos_login"
            ] = ahora

            session[
                "intentos_login"
            ] = 0

        if not empresa_terminal_id:
            mensaje_error = "Accede primero con las credenciales de tu empresa."
            return render_template("login.html", mensaje_error=mensaje_error, terminal_slug=None)

        # ------------------------------------------
        # BUSCAR ADMINISTRADOR Y EMPRESA
        # ------------------------------------------

        conexion = conectar_db()

        try:

            administrador = conexion.execute(
                """
                SELECT
                    a.id,
                    a.usuario,
                    a.email,
                    a.password_hash,
                    a.empresa_id,
                    e.nombre,
                    e.nombre_comercial,
                    e.slug,
                    e.activo
                FROM administradores a

                INNER JOIN empresas e
                    ON e.id = a.empresa_id

                WHERE a.empresa_id = ?
                  AND (
                        a.usuario = ? COLLATE NOCASE
                        OR a.email = ? COLLATE NOCASE
                  )
                LIMIT 1
                """,
                (
                    empresa_terminal_id,
                    usuario,
                    usuario,
                ),
            ).fetchone()

        finally:

            conexion.close()

        # ------------------------------------------
        # LOGIN CORRECTO
        # ------------------------------------------

        if (
            administrador
            and check_password_hash(
                administrador[3],
                password,
            )
        ):

            admin_id = administrador[0]
            empresa_id = administrador[4]
            empresa_activa = bool(
                administrador[8]
            )

            # Todo administrador debe pertenecer
            # obligatoriamente a una empresa.
            if empresa_id is None:

                current_app.logger.error(
                    "Administrador sin empresa asociada."
                )

                _limpiar_sesion_preservando_terminal()

                mensaje_error = (
                    "La cuenta de administrador no está "
                    "asociada a ninguna empresa."
                )

                return render_template(
                    "login.html",
                    mensaje_error=mensaje_error,
                    terminal_slug=_obtener_slug_terminal_actual(),
                )

            # Una empresa desactivada no puede acceder
            # al workspace aunque las credenciales
            # del administrador sean correctas.
            if not empresa_activa:

                current_app.logger.warning(
                    "Intento de acceso a una empresa "
                    "desactivada."
                )

                _limpiar_sesion_preservando_terminal()

                mensaje_error = (
                    "El acceso de esta empresa no está "
                    "disponible actualmente."
                )

                return render_template(
                    "login.html",
                    mensaje_error=mensaje_error,
                    terminal_slug=_obtener_slug_terminal_actual(),
                )

            # Eliminamos cualquier sesión anterior,
            # incluyendo posibles datos temporales
            # del contador de intentos.
            _limpiar_sesion_preservando_terminal()

            # Identidad del administrador.
            session[
                "admin_id"
            ] = admin_id

            # Tenant al que pertenece.
            session[
                "empresa_id"
            ] = empresa_id

            session.permanent = True

            current_app.logger.info(
                "Inicio de sesión de administrador "
                "correcto para empresa_id=%s.",
                empresa_id,
            )

            return redirect(
                url_for(
                    "admin.panel_admin"
                )
            )

        # ------------------------------------------
        # LOGIN INCORRECTO
        # ------------------------------------------

        intentos_realizados = (
            session.get(
                "intentos_login",
                0,
            )
            + 1
        )

        session[
            "intentos_login"
        ] = intentos_realizados

        intentos_restantes = max(
            0,
            MAX_INTENTOS_LOGIN
            - intentos_realizados,
        )

        current_app.logger.warning(
            "Intento de inicio de sesión "
            "de administrador incorrecto."
        )

        if intentos_restantes > 1:

            mensaje_error = (
                "Usuario o contraseña incorrectos. "
                f"Te quedan {intentos_restantes} intentos."
            )

        elif intentos_restantes == 1:

            mensaje_error = (
                "Usuario o contraseña incorrectos. "
                "Te queda 1 intento."
            )

        else:

            mensaje_error = (
                "Usuario o contraseña incorrectos. "
                "Has agotado los intentos disponibles. "
                "Espera un minuto antes de volver "
                "a intentarlo."
            )

    return render_template(
        "login.html",
        mensaje_error=mensaje_error,
        terminal_slug=_obtener_slug_terminal_actual(),
    )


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

    # Antes de cerrar la administración comprobamos si este
    # navegador sigue siendo un terminal autorizado.
    slug_terminal = _obtener_slug_terminal_actual()

    # Cerramos únicamente la parte administrativa de la sesión.
    # El emparejamiento del terminal se conserva.
    _limpiar_sesion_preservando_terminal()

    if habia_sesion:

        current_app.logger.info(
            "Sesión de administrador cerrada."
        )

    # Si el navegador pertenece a un terminal, volvemos
    # directamente a la pantalla compartida de fichaje.
    if slug_terminal:

        return redirect(
            url_for(
                "fichajes.inicio_empresa",
                slug=slug_terminal,
            )
        )

    # En un navegador que no sea terminal, cerramos sesión
    # y mostramos de nuevo el acceso de empresa.
    return redirect(
        url_for(
            "auth.login_admin"
        )
    )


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
# ==================================================

@auth_bp.route("/admin/recuperar-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def recuperar_password():
    empresa_id = session.get("terminal_empresa_id")
    if not empresa_id:
        return redirect(url_for("auth.login_admin"))

    mensaje = None
    mensaje_error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        conexion = conectar_db()
        token = None
        codigo = None
        try:
            admin = conexion.execute("""
                SELECT id, email FROM administradores
                WHERE empresa_id=? AND email=? COLLATE NOCASE
                LIMIT 1
            """, (empresa_id, email)).fetchone()
            if admin is not None:
                token, codigo = crear_codigo_recuperacion(conexion, admin[0], empresa_id)
            conexion.commit()
        finally:
            conexion.close()

        # Respuesta deliberadamente genérica: no revela si el correo existe.
        mensaje = "Si existe una cuenta asociada a ese correo, recibirás un código de recuperación."
        if token and codigo:
            try:
                enviar_email(
                    email,
                    "Código para recuperar tu contraseña de MAHORATIME",
                    f"Tu código de recuperación es: {codigo}\n\nCaduca en 10 minutos. Si no has solicitado este cambio, ignora este mensaje.",
                )
                return redirect(url_for("auth.verificar_recuperacion", token=token))
            except Exception:
                current_app.logger.exception("No se pudo enviar el correo de recuperación.")
                mensaje_error = "No hemos podido enviar el correo en este momento. Inténtalo más tarde."

    return render_template("recuperar_password.html", mensaje=mensaje, mensaje_error=mensaje_error, terminal_slug=_obtener_slug_terminal_actual())


@auth_bp.route("/admin/recuperar-password/<token>", methods=["GET", "POST"])
@limiter.limit("8 per minute", methods=["POST"])
def verificar_recuperacion(token):
    empresa_id = session.get("terminal_empresa_id")
    if not empresa_id:
        return redirect(url_for("auth.login_admin"))
    mensaje_error = None
    if request.method == "POST":
        conexion = conectar_db()
        try:
            resultado = verificar_codigo_recuperacion(conexion, token, request.form.get("codigo", ""))
            conexion.commit()
        except ValueError as exc:
            conexion.commit()
            resultado = None
            mensaje_error = str(exc)
        finally:
            conexion.close()
        if resultado is not None:
            if resultado[1] != empresa_id:
                abort(404)
            return redirect(url_for("auth.nueva_password_recuperacion", token=token))
    return render_template("verificar_recuperacion.html", mensaje_error=mensaje_error)


@auth_bp.route("/admin/recuperar-password/<token>/nueva", methods=["GET", "POST"])
@limiter.limit("8 per minute", methods=["POST"])
def nueva_password_recuperacion(token):
    empresa_id = session.get("terminal_empresa_id")
    if not empresa_id:
        return redirect(url_for("auth.login_admin"))
    conexion = conectar_db()
    try:
        recuperacion = obtener_recuperacion_verificada(conexion, token)
    finally:
        conexion.close()
    if recuperacion is None or recuperacion[2] != empresa_id:
        abort(404)

    mensaje_error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        repetir = request.form.get("repetir_password", "")
        if len(password) < 10:
            mensaje_error = "La contraseña debe tener al menos 10 caracteres."
        elif password != repetir:
            mensaje_error = "Las contraseñas no coinciden."
        else:
            conexion = conectar_db()
            try:
                recuperacion = obtener_recuperacion_verificada(conexion, token)
                if recuperacion is None or recuperacion[2] != empresa_id:
                    abort(404)
                administrador = conexion.execute(
                    "SELECT password_hash FROM administradores WHERE id=? AND empresa_id=? LIMIT 1",
                    (recuperacion[1], empresa_id),
                ).fetchone()
                if administrador is None:
                    abort(404)
                if check_password_hash(administrador[0], password):
                    mensaje_error = "La nueva contraseña debe ser diferente de la contraseña actual."
                    return render_template("nueva_password.html", mensaje_error=mensaje_error)
                conexion.execute(
                    "UPDATE administradores SET password_hash=? WHERE id=? AND empresa_id=?",
                    (generate_password_hash(password), recuperacion[1], empresa_id),
                )
                conexion.execute("UPDATE recuperaciones_admin SET usado=1 WHERE id=?", (recuperacion[0],))
                conexion.commit()
            finally:
                conexion.close()
            flash("Contraseña actualizada. Ya puedes iniciar sesión.", "success")
            return redirect(url_for("auth.login_admin"))

    return render_template("nueva_password.html", mensaje_error=mensaje_error)
