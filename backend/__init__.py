from pathlib import Path

from flask import Flask

from backend.config import Config

from backend.routes.admin import admin_bp
from backend.routes.auth import auth_bp
from backend.routes.empleados import empleados_bp
from backend.routes.fichajes import fichajes_bp
from backend.routes.incidencias import incidencias_bp
from backend.routes.informes import informes_bp
from backend.routes.jornadas import jornadas_bp


def create_app():

    base_dir = Path(__file__).resolve().parent.parent

    app = Flask(
        __name__,
        template_folder=str(
            base_dir / "frontend" / "templates"
        ),
        static_folder=str(
            base_dir / "frontend" / "static"
        ),
        static_url_path="/static",
    )

    app.config.from_object(Config)

    app.register_blueprint(fichajes_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(empleados_bp)
    app.register_blueprint(jornadas_bp)
    app.register_blueprint(incidencias_bp)
    app.register_blueprint(informes_bp)

    return app