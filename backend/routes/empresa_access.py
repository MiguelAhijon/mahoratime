from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from backend.database import conectar_db
from backend.extensions import limiter
from backend.services.empresa_access_service import autenticar_acceso_empresa
from backend.services.terminal_service import obtener_terminal_principal_empresa


empresa_access_bp = Blueprint("empresa_access", __name__)


@empresa_access_bp.route("/acceso", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    mensaje_error = None

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conexion = conectar_db()
        try:
            acceso = autenticar_acceso_empresa(conexion, email, password)

            if acceso is None:
                mensaje_error = "Correo electrónico o contraseña incorrectos."
            else:
                terminal = obtener_terminal_principal_empresa(conexion, acceso[1])

                if terminal is None:
                    mensaje_error = (
                        "Esta empresa todavía no tiene un terminal principal activo. "
                        "Contacta con administración."
                    )
                else:
                    conexion.commit()

                    # El acceso de empresa abre exclusivamente su terminal.
                    # No crea una sesión administrativa.
                    session.clear()
                    session["empresa_acceso_id"] = acceso[0]
                    session["empresa_acceso_empresa_id"] = acceso[1]
                    session["terminal_id"] = terminal[0]
                    session["terminal_empresa_id"] = terminal[1]
                    session.permanent = True

                    current_app.logger.info(
                        "Acceso de empresa correcto para empresa_id=%s.",
                        acceso[1],
                    )

                    return redirect(
                        url_for("fichajes.inicio_empresa", slug=acceso[7])
                    )
        finally:
            conexion.close()

    return render_template(
        "acceso_empresa.html",
        mensaje_error=mensaje_error,
    )


@empresa_access_bp.route("/acceso/salir", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("publico.landing"))
