from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    session,
    url_for,
)


backups_bp = Blueprint(
    "backups",
    __name__,
)


def requiere_admin():
    """
    Comprueba que exista una sesión
    de administrador de empresa.
    """

    return (
        "admin_id" in session
        and "empresa_id" in session
    )


def acceso_backup_no_permitido():
    """
    Impide que un administrador de empresa
    gestione backups globales de MAHORA.

    Los backups contienen la base de datos
    completa y, por tanto, pueden incluir
    información de múltiples empresas.

    Esta funcionalidad quedará reservada
    al futuro superadministrador de MAHORA.
    """

    current_app.logger.warning(
        "Intento de acceso a backups globales "
        "desde una cuenta de administrador "
        "de empresa. admin_id=%s empresa_id=%s",
        session.get("admin_id"),
        session.get("empresa_id"),
    )

    flash(
        "La gestión de copias de seguridad "
        "está reservada a la administración "
        "global de MAHORA.",
        "error",
    )

    return redirect(
        url_for("admin.panel_admin")
    )


@backups_bp.route("/admin/backups")
def backups():
    """
    Los administradores de empresa no pueden
    acceder a los backups globales.
    """

    if not requiere_admin():
        return redirect("/admin/login")

    return acceso_backup_no_permitido()


@backups_bp.route(
    "/admin/backups/crear",
    methods=["POST"],
)
def crear_backup_manual():
    """
    Impide que un administrador de empresa
    cree manualmente un backup global.
    """

    if not requiere_admin():
        return redirect("/admin/login")

    return acceso_backup_no_permitido()


@backups_bp.route(
    "/admin/backups/restaurar",
    methods=["POST"],
)
def restaurar():
    """
    Impide que un administrador de empresa
    restaure la base de datos global.
    """

    if not requiere_admin():
        return redirect("/admin/login")

    return acceso_backup_no_permitido()