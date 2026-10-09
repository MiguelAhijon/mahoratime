import os
from pathlib import Path

from flask import Flask

from backend.config import (
    DevelopmentConfig,
    ProductionConfig,
)
from backend.extensions import csrf, limiter

from backend.routes.admin import admin_bp
from backend.routes.auth import auth_bp
from backend.routes.backups import backups_bp
from backend.routes.empleados import empleados_bp
from backend.routes.fichajes import fichajes_bp
from backend.routes.incidencias import incidencias_bp
from backend.routes.informes import informes_bp
from backend.routes.jornadas import jornadas_bp

from backend.services.backup_service import (
    ejecutar_backup_automatico,
)


def create_app(testing=False):

    base_dir = (
        Path(__file__)
        .resolve()
        .parent
        .parent
    )

    app = Flask(
        __name__,
        template_folder=str(
            base_dir
            / "frontend"
            / "templates"
        ),
        static_folder=str(
            base_dir
            / "frontend"
            / "static"
        ),
        static_url_path="/static",
    )

    # ------------------------------------------
    # SELECCIONAR ENTORNO
    # ------------------------------------------

    entorno = os.environ.get(
        "APP_ENV",
        "development"
    ).lower()

    if entorno == "production":

        app.config.from_object(
            ProductionConfig
        )

    else:

        app.config.from_object(
            DevelopmentConfig
        )

    # ------------------------------------------
    # CONFIGURACIÓN DE TESTING
    # ------------------------------------------

    if testing:

        app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            RATELIMIT_ENABLED=False,
        )

    # ------------------------------------------
    # INICIALIZAR EXTENSIONES
    # ------------------------------------------

    csrf.init_app(app)
    limiter.init_app(app)

    # ------------------------------------------
    # REGISTRAR BLUEPRINTS
    # ------------------------------------------

    app.register_blueprint(
        fichajes_bp
    )

    app.register_blueprint(
        auth_bp
    )

    app.register_blueprint(
        admin_bp
    )

    app.register_blueprint(
        empleados_bp
    )

    app.register_blueprint(
        jornadas_bp
    )

    app.register_blueprint(
        incidencias_bp
    )

    app.register_blueprint(
        informes_bp
    )

    app.register_blueprint(
        backups_bp
    )

    # ------------------------------------------
    # COPIA DE SEGURIDAD AUTOMÁTICA
    # ------------------------------------------

    if not testing:

        try:

            resultado_backup = (
                ejecutar_backup_automatico()
            )

            if (
                resultado_backup[
                    "backup_creado"
                ]
                is not None
            ):

                print(
                    "[BACKUP] Copia automática "
                    "creada correctamente:"
                )

                print(
                    resultado_backup[
                        "backup_creado"
                    ]
                )

            else:

                print(
                    "[BACKUP] Ya existe una "
                    "copia automática de hoy."
                )

            eliminados = (
                resultado_backup[
                    "backups_eliminados"
                ]
            )

            if eliminados > 0:

                print(
                    f"[BACKUP] {eliminados} "
                    "copia(s) automática(s) "
                    "antigua(s) eliminada(s)."
                )

        except Exception as error:

            print(
                "[BACKUP] ERROR al crear "
                "la copia automática:"
            )

            print(error)

    return app