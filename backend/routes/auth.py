import time

from flask import (
    Blueprint,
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
    if session.get("admin_id"):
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

        # ------------------------------------------
        # BUSCAR ADMINISTRADOR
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
            WHERE usuario = ?
            """,
            (usuario,),
        ).fetchone()

        conexion.close()

        # ------------------------------------------
        # LOGIN CORRECTO
        # ------------------------------------------

        if (
            administrador
            and check_password_hash(
                administrador[2],
                password,
            )
        ):

            # Guardamos la identidad y la empresa
            # antes de limpiar la sesión.
            admin_id = administrador[0]
            empresa_id = administrador[3]

            # Todo administrador de empresa debe
            # pertenecer obligatoriamente a una empresa.
            if empresa_id is None:

                current_app.logger.error(
                    "Administrador sin empresa asociada."
                )

                session.clear()

                mensaje_error = (
                    "La cuenta de administrador no está "
                    "asociada a ninguna empresa."
                )

                return render_template(
                    "login.html",
                    mensaje_error=mensaje_error,
                )

            # Eliminamos todos los datos temporales
            # de la sesión anterior.
            session.clear()

            # Guardamos la identidad del administrador
            # y la empresa a la que pertenece.
            session["admin_id"] = admin_id
            session["empresa_id"] = empresa_id

            # Aplicamos la duración configurada.
            session.permanent = True

            current_app.logger.info(
                "Inicio de sesión de "
                "administrador correcto."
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

    session.clear()

    if habia_sesion:

        current_app.logger.info(
            "Sesión de administrador cerrada."
        )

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

        session.clear()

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
            session.clear()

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
        session.clear()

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