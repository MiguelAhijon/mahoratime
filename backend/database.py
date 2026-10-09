from pathlib import Path
import sqlite3

from flask import current_app, has_app_context


BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_PATH = BASE_DIR / "control_horario.db"


def obtener_ruta_db():
    """
    Devuelve la base de datos que debe utilizar la aplicación.

    En funcionamiento normal utiliza control_horario.db.
    Durante los tests permite utilizar una base temporal.
    """

    if has_app_context():

        ruta_configurada = current_app.config.get(
            "DATABASE_PATH"
        )

        if ruta_configurada:
            return ruta_configurada

    return DATABASE_PATH


def conectar_db():
    """Abre una conexión con la base de datos configurada."""

    return sqlite3.connect(
        obtener_ruta_db()
    )