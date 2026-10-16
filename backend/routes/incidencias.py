from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
)

from backend.services.incidencias_service import (
    cerrar_jornada_manualmente,
    obtener_historial_correcciones,
    obtener_jornadas_abiertas,
)


incidencias_bp = Blueprint(
    "incidencias",
    __name__
)


@incidencias_bp.route("/admin/incidencias")
def incidencias():

    if (
        "admin_id" not in session
        or "empresa_id" not in session
    ):
        return redirect("/admin/login")

    empresa_id = session["empresa_id"]

    jornadas_abiertas = obtener_jornadas_abiertas(
        empresa_id
    )

    correcciones = obtener_historial_correcciones(
        empresa_id
    )

    return render_template(
        "incidencias.html",
        incidencias=jornadas_abiertas,
        correcciones=correcciones,
    )


@incidencias_bp.route(
    "/admin/incidencias/<int:fichaje_id>/cerrar",
    methods=["POST"]
)
def cerrar_incidencia(fichaje_id):

    if (
        "admin_id" not in session
        or "empresa_id" not in session
    ):
        return redirect("/admin/login")

    fecha_salida = request.form.get(
        "fecha_salida",
        ""
    )

    hora_salida = request.form.get(
        "hora_salida",
        ""
    )

    motivo = request.form.get(
        "motivo",
        ""
    )

    correcto, mensaje = cerrar_jornada_manualmente(
        fichaje_id=fichaje_id,
        administrador_id=session["admin_id"],
        empresa_id=session["empresa_id"],
        fecha_salida=fecha_salida,
        hora_salida=hora_salida,
        motivo=motivo,
    )

    if correcto:
        flash(
            mensaje,
            "exito"
        )

    else:
        flash(
            mensaje,
            "error"
        )

    return redirect("/admin/incidencias")