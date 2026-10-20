import os
from pathlib import Path

from flask import Flask, session

from backend.config import (
    DevelopmentConfig,
    ProductionConfig,
)
from backend.database import conectar_db
from backend.error_handlers import (
    registrar_manejadores_errores,
)
from backend.extensions import csrf, limiter
from backend.logging_config import configurar_logging

from backend.routes.admin import admin_bp
from backend.routes.auth import auth_bp
from backend.routes.backups import backups_bp
from backend.routes.datos import datos_bp
from backend.routes.empleados import empleados_bp
from backend.routes.fichajes import fichajes_bp
from backend.routes.incidencias import incidencias_bp
from backend.routes.informes import informes_bp
from backend.routes.jornadas import jornadas_bp
from backend.routes.webauthn import webauthn_bp
from backend.routes.terminal import terminal_bp
from backend.services.backup_service import (
    ejecutar_backup_automatico,
)
from backend.services.empresa_service import (
    obtener_empresa_activa_por_id,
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
    # CONFIGURAR LOGGING
    # ------------------------------------------

    configurar_logging(
        app,
        base_dir,
    )

    if not testing:

        app.logger.info(
            "Aplicación iniciada."
        )

    # ------------------------------------------
    # INICIALIZAR EXTENSIONES
    # ------------------------------------------

    csrf.init_app(app)
    limiter.init_app(app)

    # ------------------------------------------
    # CONTEXTO GLOBAL DE EMPRESA
    # ------------------------------------------

    @app.context_processor
    def inyectar_empresa_actual():
        """
        Expone empresa_actual a todas las plantillas.

        La empresa se obtiene exclusivamente a partir
        del empresa_id guardado en la sesión autenticada.
        Nunca se confía en un ID recibido desde HTML o URL.
        """

        empresa_id = session.get("empresa_id")

        if empresa_id is None:
            return {
                "empresa_actual": None,
            }

        conexion = conectar_db()

        try:
            empresa_actual = (
                obtener_empresa_activa_por_id(
                    conexion,
                    empresa_id,
                )
            )
        finally:
            conexion.close()

        return {
            "empresa_actual": empresa_actual,
        }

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

    app.register_blueprint(
        datos_bp
    )

    app.register_blueprint(
        webauthn_bp
    )

    app.register_blueprint(
        terminal_bp
    )

    # ------------------------------------------
    # MANEJADORES GLOBALES DE ERRORES
    # ------------------------------------------

    registrar_manejadores_errores(
        app
    )

    # ------------------------------------------
    # COPIA DE SEGURIDAD AUTOMÁTICA
    # ------------------------------------------

    if not testing:

        try:

            resultado_backup = (
                ejecutar_backup_automatico()
            )

            backup_creado = (
                resultado_backup[
                    "backup_creado"
                ]
            )

            if backup_creado is not None:

                app.logger.info(
                    "Backup automático creado "
                    "correctamente: %s",
                    backup_creado.name,
                )

            else:

                app.logger.info(
                    "Ya existe una copia "
                    "automática de hoy."
                )

            eliminados = (
                resultado_backup[
                    "backups_eliminados"
                ]
            )

            if eliminados > 0:

                app.logger.info(
                    "%s copia(s) automática(s) "
                    "antigua(s) eliminada(s).",
                    eliminados,
                )

        except Exception:

            app.logger.exception(
                "Error al crear la copia "
                "de seguridad automática."
            )

    return app
