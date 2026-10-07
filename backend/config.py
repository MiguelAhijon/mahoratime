import os


class Config:
    """
    Configuración general de Flask.

    Durante el desarrollo se mantiene una clave por defecto.
    Antes de producción debe definirse SECRET_KEY en una variable
    de entorno y desactivar debug.
    """
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "clave-temporal-desarrollo"
    )
