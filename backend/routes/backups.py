from datetime import datetime
from pathlib import Path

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

from backend.services.backup_service import (
    crear_backup,
    listar_backups,
    restaurar_backup,
    verificar_compatibilidad_backup,
)


backups_bp = Blueprint(
    "backups",
    __name__
)


def requiere_admin():
    """Comprueba que exista una sesión de administrador activa."""
    return "admin_id" in session


def obtener_tipo_backup(nombre):
    """Obtiene el tipo de copia a partir de su nombre."""

    if "_automatico_" in nombre:
        return "Automática"

    if "_manual_" in nombre:
        return "Manual"

    if "_emergencia_" in nombre:
        return "Emergencia"

    return "Antigua"


@backups_bp.route("/admin/backups")
def backups():
    """Muestra las copias de seguridad disponibles."""

    if not requiere_admin():
        return redirect("/admin/login")

    copias = []

    for ruta in listar_backups():

        valido, mensaje = (
            verificar_compatibilidad_backup(
                ruta
            )
        )

        fecha_modificacion = (
            datetime.fromtimestamp(
                ruta.stat().st_mtime
            )
        )

        copias.append({
            "nombre": ruta.name,
            "tipo": obtener_tipo_backup(
                ruta.name
            ),
            "fecha": fecha_modificacion.strftime(
                "%d/%m/%Y"
            ),
            "hora": fecha_modificacion.strftime(
                "%H:%M:%S"
            ),
            "valido": valido,
            "mensaje": mensaje,
            "tamano": round(
                ruta.stat().st_size
                / (1024 * 1024),
                2
            ),
        })

    return render_template(
        "backups.html",
        copias=copias,
    )


@backups_bp.route(
    "/admin/backups/crear",
    methods=["POST"]
)
def crear_backup_manual():
    """Crea una copia manual desde administración."""

    if not requiere_admin():
        return redirect("/admin/login")

    try:

        ruta = crear_backup(
            tipo="manual"
        )

        current_app.logger.info(
            "Backup manual creado correctamente: %s",
            ruta.name,
        )

        flash(
            f"Copia de seguridad creada correctamente: "
            f"{ruta.name}",
            "success"
        )

    except Exception:

        current_app.logger.exception(
            "Error al crear un backup manual."
        )

        flash(
            "No se pudo crear la copia de seguridad.",
            "error"
        )

    return redirect(
        url_for("backups.backups")
    )


@backups_bp.route(
    "/admin/backups/restaurar",
    methods=["POST"]
)
def restaurar():
    """Restaura una copia seleccionada."""

    if not requiere_admin():
        return redirect("/admin/login")

    nombre = request.form.get(
        "backup",
        ""
    ).strip()

    # Impedimos recibir rutas arbitrarias.
    nombre_seguro = Path(nombre).name

    backups_disponibles = {
        ruta.name: ruta
        for ruta in listar_backups()
    }

    if (
        not nombre_seguro
        or nombre_seguro not in backups_disponibles
    ):

        current_app.logger.warning(
            "Intento de restauración con "
            "una copia inexistente o no permitida."
        )

        flash(
            "La copia seleccionada no existe.",
            "error"
        )

        return redirect(
            url_for("backups.backups")
        )

    ruta_backup = (
        backups_disponibles[
            nombre_seguro
        ]
    )

    current_app.logger.warning(
        "Inicio de restauración del backup: %s",
        ruta_backup.name,
    )

    try:

        resultado = restaurar_backup(
            ruta_backup
        )

        emergencia = (
            resultado[
                "backup_emergencia"
            ].name
        )

        current_app.logger.info(
            "Backup de emergencia creado "
            "antes de la restauración: %s",
            emergencia,
        )

        current_app.logger.info(
            "Restauración completada "
            "correctamente desde: %s",
            ruta_backup.name,
        )

        flash(
            "Copia restaurada correctamente. "
            "Antes de la restauración se creó "
            f"la copia de emergencia: {emergencia}",
            "success"
        )

    except Exception:

        current_app.logger.exception(
            "Error durante la restauración "
            "del backup: %s",
            ruta_backup.name,
        )

        flash(
            "No se pudo restaurar la copia "
            "de seguridad.",
            "error"
        )

    return redirect(
        url_for("backups.backups")
    )