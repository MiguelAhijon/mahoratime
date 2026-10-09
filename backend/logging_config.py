import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configurar_logging(app, base_dir):
    """
    Configura el sistema de logs de la aplicación.

    Los eventos se guardan en:
    logs/control_horario.log

    El archivo rota automáticamente para evitar
    que crezca indefinidamente.
    """

    # Durante los tests no escribimos logs
    # en el disco del proyecto.
    if app.config.get("TESTING"):
        return

    logs_dir = (
        Path(base_dir)
        / "logs"
    )

    logs_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    ruta_log = (
        logs_dir
        / "control_horario.log"
    )

    # Evita añadir varios handlers si
    # create_app() se ejecuta más de una vez.
    for handler in app.logger.handlers:
        if getattr(
            handler,
            "_control_horario_handler",
            False,
        ):
            return

    handler = RotatingFileHandler(
        ruta_log,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )

    handler._control_horario_handler = True

    formato = logging.Formatter(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(name)s | "
        "%(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handler.setFormatter(
        formato
    )

    handler.setLevel(
        logging.INFO
    )

    app.logger.setLevel(
        logging.INFO
    )

    app.logger.addHandler(
        handler
    )