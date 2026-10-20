import click

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from backend.database import conectar_db
from backend.extensions import limiter

from backend.services.superadmin_service import (
    autenticar_superadministrador,
    crear_superadministrador,
    obtener_detalle_empresa,
    obtener_empresas_plataforma,
    obtener_resumen_plataforma,
    obtener_superadministrador_activo,
    registrar_ultimo_acceso,
)


superadmin_bp = Blueprint(
    "superadmin",
    __name__,
)


def obtener_superadmin_sesion():
    """
    Obtiene el superadministrador autenticado.

    Una sesión normal de empresa no concede
    acceso a la administración global.
    """

    superadmin_id = session.get(
        "superadmin_id"
    )

    if superadmin_id is None:
        return None

    conexion = conectar_db()

    try:

        return (
            obtener_superadministrador_activo(
                conexion,
                superadmin_id,
            )
        )

    finally:

        conexion.close()


@superadmin_bp.route(
    "/mahora/login",
    methods=["GET", "POST"],
)
@limiter.limit(
    "5 per minute",
    methods=["POST"],
)
def login():

    if obtener_superadmin_sesion():

        return redirect(
            url_for(
                "superadmin.empresas"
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

        conexion = conectar_db()

        try:

            superadmin = (
                autenticar_superadministrador(
                    conexion,
                    usuario,
                    password,
                )
            )

            if superadmin is not None:

                superadmin_id = (
                    superadmin[0]
                )

                registrar_ultimo_acceso(
                    conexion,
                    superadmin_id,
                )

                session.clear()

                session[
                    "superadmin_id"
                ] = superadmin_id

                session.permanent = True

                current_app.logger.info(
                    "Inicio de sesión de "
                    "superadministrador correcto."
                )

                return redirect(
                    url_for(
                        "superadmin.empresas"
                    )
                )

        finally:

            conexion.close()

        current_app.logger.warning(
            "Intento de inicio de sesión "
            "de superadministrador incorrecto."
        )

        mensaje_error = (
            "Usuario o contraseña incorrectos."
        )

    return render_template(
        "superadmin_login.html",
        mensaje_error=mensaje_error,
    )


@superadmin_bp.route(
    "/mahora/logout",
    methods=["POST"],
)
def logout():

    habia_sesion = bool(
        session.get(
            "superadmin_id"
        )
    )

    session.clear()

    if habia_sesion:

        current_app.logger.info(
            "Sesión de superadministrador "
            "cerrada."
        )

    return redirect(
        url_for(
            "superadmin.login"
        )
    )


@superadmin_bp.route("/mahora")
def inicio():

    if not obtener_superadmin_sesion():

        return redirect(
            url_for(
                "superadmin.login"
            )
        )

    return redirect(
        url_for(
            "superadmin.empresas"
        )
    )


@superadmin_bp.route(
    "/mahora/empresas"
)
def empresas():

    superadmin = (
        obtener_superadmin_sesion()
    )

    if superadmin is None:

        session.pop(
            "superadmin_id",
            None,
        )

        return redirect(
            url_for(
                "superadmin.login"
            )
        )

    conexion = conectar_db()

    try:

        resumen = (
            obtener_resumen_plataforma(
                conexion
            )
        )

        empresas_plataforma = (
            obtener_empresas_plataforma(
                conexion
            )
        )

    finally:

        conexion.close()

    return render_template(
        "superadmin_empresas.html",
        superadmin=superadmin,
        resumen=resumen,
        empresas=empresas_plataforma,
    )


@superadmin_bp.route(
    "/mahora/empresas/<int:empresa_id>"
)
def detalle_empresa(
    empresa_id,
):

    superadmin = (
        obtener_superadmin_sesion()
    )

    if superadmin is None:

        session.pop(
            "superadmin_id",
            None,
        )

        return redirect(
            url_for(
                "superadmin.login"
            )
        )

    conexion = conectar_db()

    try:

        empresa = obtener_detalle_empresa(
            conexion,
            empresa_id,
        )

    finally:

        conexion.close()

    if empresa is None:

        abort(404)

    return render_template(
        "superadmin_empresa_detalle.html",
        superadmin=superadmin,
        empresa=empresa,
    )


@click.command(
    "mahora-crear-superadmin"
)
@click.option(
    "--usuario",
    prompt="Usuario",
)
def crear_superadmin_command(
    usuario,
):
    """
    Crea localmente un superadministrador.

    La contraseña se introduce de forma oculta
    y no queda escrita en el código.
    """

    password = click.prompt(
        "Contraseña",
        hide_input=True,
        confirmation_prompt=True,
    )

    conexion = conectar_db()

    try:

        superadmin_id = (
            crear_superadministrador(
                conexion,
                usuario,
                password,
            )
        )

    except ValueError as exc:

        raise click.ClickException(
            str(exc)
        ) from exc

    finally:

        conexion.close()

    click.echo(
        "Superadministrador creado "
        f"correctamente con ID "
        f"{superadmin_id}."
    )