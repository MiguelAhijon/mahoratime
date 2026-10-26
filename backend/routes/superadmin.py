import click

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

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

from backend.services.plan_service import (
    crear_plan,
    obtener_planes,
)
from backend.services.aprovisionamiento_service import aprovisionar_registro_pagado
from backend.services.suscripcion_service import (
    cambiar_estado_suscripcion,
    obtener_resumen_suscripciones,
    obtener_solicitud_suscripcion,
    obtener_solicitudes_suscripcion,
    obtener_suscripciones_plataforma,
)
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
    """

    superadmin_id = session.get(
        "superadmin_id"
    )

    if superadmin_id is None:
        return None

    conexion = conectar_db()

    try:

        return obtener_superadministrador_activo(
            conexion,
            superadmin_id,
        )

    finally:

        conexion.close()


def convertir_precio_a_centimos(
    valor,
    nombre_campo,
):
    """
    Convierte euros introducidos por formulario
    a céntimos enteros.
    """

    valor = (
        valor
        or ""
    ).strip()

    if not valor:
        return None

    valor = valor.replace(
        ",",
        ".",
    )

    try:

        precio = Decimal(valor)

    except InvalidOperation as exc:

        raise ValueError(
            f"{nombre_campo} debe ser un importe válido."
        ) from exc

    if not precio.is_finite():

        raise ValueError(
            f"{nombre_campo} debe ser un importe válido."
        )

    if precio < 0:

        raise ValueError(
            f"{nombre_campo} no puede ser negativo."
        )

    centimos = (
        precio * Decimal("100")
    ).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP,
    )

    return int(centimos)


def convertir_entero_opcional(
    valor,
    nombre_campo,
    minimo=None,
):
    """
    Convierte un campo opcional en entero.
    """

    valor = (
        valor
        or ""
    ).strip()

    if not valor:
        return None

    try:

        numero = int(valor)

    except ValueError as exc:

        raise ValueError(
            f"{nombre_campo} debe ser un número entero."
        ) from exc

    if (
        minimo is not None
        and numero < minimo
    ):

        raise ValueError(
            f"{nombre_campo} debe ser igual o mayor que {minimo}."
        )

    return numero


@superadmin_bp.route(
    "/mahora/login",
    methods=["GET", "POST"],
)
@limiter.limit(
    "5 per minute",
    methods=["POST"],
)
def login():
    """
    Acceso global al Command Center de MAHORATIME.

    La interfaz utiliza el email como identificador
    del superadministrador.
    """

    if obtener_superadmin_sesion():

        return redirect(
            url_for(
                "superadmin.empresas"
            )
        )

    mensaje_error = None

    if request.method == "POST":

        email = request.form.get(
            "email",
            "",
        ).strip().lower()

        password = request.form.get(
            "password",
            "",
        )

        conexion = conectar_db()

        try:

            superadmin = (
                autenticar_superadministrador(
                    conexion,
                    email,
                    password,
                )
            )

            if superadmin is not None:

                superadmin_id = superadmin[0]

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
            "Correo electrónico o contraseña "
            "incorrectos."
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
            "Sesión de superadministrador cerrada."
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

    superadmin = obtener_superadmin_sesion()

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

        resumen = obtener_resumen_plataforma(
            conexion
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
        seccion_activa="empresas",
    )


@superadmin_bp.route(
    "/mahora/empresas/<int:empresa_id>"
)
def detalle_empresa(
    empresa_id,
):

    superadmin = obtener_superadmin_sesion()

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
        seccion_activa="empresas",
    )


@superadmin_bp.route(
    "/mahora/planes",
    methods=["GET", "POST"],
)
def planes():
    """
    Gestiona el catálogo comercial de MAHORATIME.
    """

    superadmin = obtener_superadmin_sesion()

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

    mensaje_error = None
    mensaje_exito = None

    formulario = {
        "nombre": "",
        "codigo": "",
        "descripcion": "",
        "precio_mensual": "",
        "precio_anual": "",
        "limite_empleados": "",
        "orden": "0",
        "activo": True,
        "visible_publicamente": True,
    }

    if request.method == "POST":

        formulario = {
            "nombre": request.form.get(
                "nombre",
                "",
            ).strip(),
            "codigo": request.form.get(
                "codigo",
                "",
            ).strip(),
            "descripcion": request.form.get(
                "descripcion",
                "",
            ).strip(),
            "precio_mensual": request.form.get(
                "precio_mensual",
                "",
            ).strip(),
            "precio_anual": request.form.get(
                "precio_anual",
                "",
            ).strip(),
            "limite_empleados": request.form.get(
                "limite_empleados",
                "",
            ).strip(),
            "orden": request.form.get(
                "orden",
                "0",
            ).strip(),
            "activo": (
                request.form.get(
                    "activo"
                )
                == "1"
            ),
            "visible_publicamente": (
                request.form.get(
                    "visible_publicamente"
                )
                == "1"
            ),
        }

        conexion = conectar_db()

        try:

            precio_mensual_centimos = (
                convertir_precio_a_centimos(
                    formulario[
                        "precio_mensual"
                    ],
                    "El precio mensual",
                )
            )

            precio_anual_centimos = (
                convertir_precio_a_centimos(
                    formulario[
                        "precio_anual"
                    ],
                    "El precio anual",
                )
            )

            limite_empleados = (
                convertir_entero_opcional(
                    formulario[
                        "limite_empleados"
                    ],
                    "El límite de empleados",
                    minimo=1,
                )
            )

            orden = convertir_entero_opcional(
                formulario[
                    "orden"
                ],
                "El orden",
                minimo=0,
            )

            if orden is None:
                orden = 0

            crear_plan(
                conexion,
                nombre=formulario[
                    "nombre"
                ],
                codigo=formulario[
                    "codigo"
                ],
                descripcion=formulario[
                    "descripcion"
                ],
                precio_mensual_centimos=(
                    precio_mensual_centimos
                ),
                precio_anual_centimos=(
                    precio_anual_centimos
                ),
                limite_empleados=(
                    limite_empleados
                ),
                activo=formulario[
                    "activo"
                ],
                visible_publicamente=formulario[
                    "visible_publicamente"
                ],
                orden=orden,
            )

            conexion.commit()

            current_app.logger.info(
                "Plan comercial de MAHORATIME "
                "creado correctamente."
            )

            return redirect(
                url_for(
                    "superadmin.planes",
                    creado="1",
                )
            )

        except ValueError as exc:

            conexion.rollback()
            mensaje_error = str(exc)

        finally:

            conexion.close()

    if (
        request.method == "GET"
        and request.args.get(
            "creado"
        ) == "1"
    ):

        mensaje_exito = (
            "Plan creado correctamente."
        )

    conexion = conectar_db()

    try:

        planes_plataforma = obtener_planes(
            conexion
        )

    finally:

        conexion.close()

    return render_template(
        "superadmin_planes.html",
        superadmin=superadmin,
        planes=planes_plataforma,
        formulario=formulario,
        mensaje_error=mensaje_error,
        mensaje_exito=mensaje_exito,
        seccion_activa="planes",
    )


@superadmin_bp.route(
    "/mahora/suscripciones"
)
def suscripciones():

    superadmin = obtener_superadmin_sesion()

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

        resumen = obtener_resumen_suscripciones(
            conexion
        )

        solicitudes = (
            obtener_solicitudes_suscripcion(
                conexion
            )
        )

        suscripciones_plataforma = (
            obtener_suscripciones_plataforma(
                conexion
            )
        )

    finally:

        conexion.close()

    return render_template(
        "superadmin_suscripciones.html",
        superadmin=superadmin,
        resumen=resumen,
        solicitudes=solicitudes,
        suscripciones=suscripciones_plataforma,
        seccion_activa="suscripciones",
    )


@superadmin_bp.route(
    "/mahora/suscripciones/<int:registro_id>"
)
def detalle_suscripcion(
    registro_id,
):

    superadmin = obtener_superadmin_sesion()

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

        solicitud = (
            obtener_solicitud_suscripcion(
                conexion,
                registro_id,
            )
        )

    finally:

        conexion.close()

    if solicitud is None:
        abort(404)

    return render_template(
        "superadmin_suscripcion_detalle.html",
        superadmin=superadmin,
        solicitud=solicitud,
        seccion_activa="suscripciones",
    )


@superadmin_bp.route("/mahora/suscripciones/<int:registro_id>/confirmar-pago", methods=["POST"])
def confirmar_pago_suscripcion(registro_id):
    """Confirmación manual de desarrollo. En producción la llamará el webhook del proveedor de pago."""
    superadmin = obtener_superadmin_sesion()
    if superadmin is None:
        session.pop("superadmin_id", None)
        return redirect(url_for("superadmin.login"))
    conexion = conectar_db()
    try:
        empresa_id = aprovisionar_registro_pagado(conexion, registro_id, proveedor_pago="manual-superadmin")
        conexion.commit()
        current_app.logger.info("Empresa aprovisionada tras confirmación de pago. empresa_id=%s registro_id=%s", empresa_id, registro_id)
    except ValueError as exc:
        conexion.rollback()
        return str(exc), 400
    except Exception:
        conexion.rollback(); raise
    finally:
        conexion.close()
    return redirect(url_for("superadmin.detalle_empresa", empresa_id=empresa_id))


@superadmin_bp.route(
    "/mahora/suscripciones/activas/<int:suscripcion_id>/estado",
    methods=["POST"],
)
def cambiar_estado_suscripcion_superadmin(suscripcion_id):
    """Permite al Superadmin cambiar el estado comercial de una suscripción."""
    superadmin = obtener_superadmin_sesion()
    if superadmin is None:
        session.pop("superadmin_id", None)
        return redirect(url_for("superadmin.login"))

    nuevo_estado = request.form.get("estado", "").strip().lower()
    conexion = conectar_db()
    try:
        cambiar_estado_suscripcion(conexion, suscripcion_id, nuevo_estado)
        conexion.commit()
        current_app.logger.info(
            "Estado de suscripción actualizado. suscripcion_id=%s estado=%s",
            suscripcion_id,
            nuevo_estado,
        )
    except ValueError as exc:
        conexion.rollback()
        return str(exc), 400
    finally:
        conexion.close()

    return redirect(url_for("superadmin.suscripciones"))


@click.command(
    "mahora-crear-superadmin"
)
@click.option(
    "--usuario",
    prompt="Nombre",
)
@click.option(
    "--email",
    prompt="Correo electrónico",
)
def crear_superadmin_command(
    usuario,
    email,
):
    """
    Crea localmente un superadministrador
    global de MAHORATIME.
    """

    password = click.prompt(
        "Contraseña",
        hide_input=True,
        confirmation_prompt=True,
    )

    conexion = conectar_db()

    try:

        superadmin_id = crear_superadministrador(
            conexion,
            usuario,
            password,
            email=email,
        )

    except ValueError as exc:

        raise click.ClickException(
            str(exc)
        ) from exc

    finally:

        conexion.close()

    click.echo(
        "Superadministrador creado "
        "correctamente con ID "
        f"{superadmin_id}."
    )