from flask import (
    current_app,
    render_template,
    request,
)


def registrar_manejadores_errores(app):
    """
    Registra los manejadores globales de errores
    utilizados por la aplicación.
    """

    @app.errorhandler(403)
    def error_403(error):
        """
        Muestra una página amigable cuando
        el acceso a un recurso está prohibido.
        """

        current_app.logger.warning(
            "Acceso prohibido: %s %s",
            request.method,
            request.path,
        )

        return (
            render_template(
                "errors/403.html"
            ),
            403,
        )

    @app.errorhandler(404)
    def error_404(error):
        """
        Muestra una página amigable cuando
        la ruta solicitada no existe.
        """

        current_app.logger.warning(
            "Página no encontrada: %s %s",
            request.method,
            request.path,
        )

        return (
            render_template(
                "errors/404.html"
            ),
            404,
        )

    @app.errorhandler(500)
    def error_500(error):
        """
        Oculta los detalles técnicos de los
        errores internos al usuario.
        """

        current_app.logger.error(
            "Error interno del servidor "
            "durante %s %s.",
            request.method,
            request.path,
        )

        return (
            render_template(
                "errors/500.html"
            ),
            500,
        )