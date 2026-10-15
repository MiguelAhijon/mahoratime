import os
from datetime import timedelta


class Config:
    """Configuración común de la aplicación."""

    SECRET_KEY = os.environ.get("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "No se ha configurado la variable de entorno SECRET_KEY."
        )

    # ---------------------------------------------------------
    # WEBAUTHN
    # ---------------------------------------------------------

    WEBAUTHN_RP_ID = os.environ.get(
        "WEBAUTHN_RP_ID",
        "localhost",
    )

    WEBAUTHN_RP_NAME = os.environ.get(
        "WEBAUTHN_RP_NAME",
        "MAIS Control Horario",
    )

    WEBAUTHN_ORIGIN = os.environ.get(
        "WEBAUTHN_ORIGIN",
        "http://localhost:5000",
    )

    # URL pública desde la que el móvil accede al sistema.
    #
    # En desarrollo normal será localhost.
    # Durante la prueba móvil será el túnel HTTPS.
    # En producción será el dominio definitivo.

    PUBLIC_BASE_URL = os.environ.get(
        "PUBLIC_BASE_URL",
        "http://localhost:5000",
    ).rstrip("/")

    # ---------------------------------------------------------
    # SESIÓN
    # ---------------------------------------------------------

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    PERMANENT_SESSION_LIFETIME = timedelta(
        hours=8
    )


class DevelopmentConfig(Config):
    """Configuración utilizada mientras desarrollamos."""

    DEBUG = True

    # Flask sigue funcionando internamente mediante HTTP.
    # Cloudflare proporciona HTTPS hacia el exterior.
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Configuración utilizada cuando la aplicación está en producción."""

    DEBUG = False

    SESSION_COOKIE_SECURE = True