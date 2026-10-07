import os
from datetime import timedelta


class Config:
    """Configuración común de la aplicación."""

    SECRET_KEY = os.environ.get("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "No se ha configurado la variable de entorno SECRET_KEY."
        )

    # Seguridad de las cookies de sesión.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Duración máxima de una sesión permanente.
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)


class DevelopmentConfig(Config):
    """Configuración utilizada mientras desarrollamos."""

    DEBUG = True

    # En localhost trabajamos mediante HTTP.
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Configuración utilizada cuando la aplicación está en producción."""

    DEBUG = False

    # En producción esta opción debe utilizarse cuando
    # la aplicación esté servida mediante HTTPS.
    SESSION_COOKIE_SECURE = True