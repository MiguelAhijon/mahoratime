import logging

from flask import abort


def test_error_404_muestra_pagina_personalizada(
    client,
):
    """
    Una ruta inexistente debe devolver
    nuestra página personalizada de error 404.
    """

    respuesta = client.get(
        "/ruta-que-no-existe"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 404

    assert "404" in contenido

    assert (
        "Esta página no existe"
        in contenido
    )

    assert (
        "PÁGINA NO ENCONTRADA"
        in contenido
    )


def test_error_404_genera_log_warning(
    client,
    caplog,
):
    """
    Un error 404 debe quedar registrado
    como una advertencia.
    """

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):
        client.get(
            "/ruta-inexistente-para-log"
        )

    assert (
        "Página no encontrada: "
        "GET /ruta-inexistente-para-log"
        in caplog.text
    )


def test_error_403_muestra_pagina_personalizada(
    app,
    client,
):
    """
    Un error 403 debe devolver nuestra
    página personalizada de acceso prohibido.
    """

    @app.route(
        "/test-error-403"
    )
    def provocar_error_403():
        abort(403)

    respuesta = client.get(
        "/test-error-403"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 403

    assert "403" in contenido

    assert (
        "No tienes acceso a este recurso"
        in contenido
    )

    assert (
        "ACCESO NO PERMITIDO"
        in contenido
    )


def test_error_403_genera_log_warning(
    app,
    client,
    caplog,
):
    """
    Un error 403 debe quedar registrado
    como una advertencia.
    """

    @app.route(
        "/test-error-403-log"
    )
    def provocar_error_403_log():
        abort(403)

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):
        client.get(
            "/test-error-403-log"
        )

    assert (
        "Acceso prohibido: "
        "GET /test-error-403-log"
        in caplog.text
    )


def test_error_500_muestra_pagina_personalizada(
    app,
    client,
):
    """
    Un error interno debe devolver nuestra
    página personalizada sin mostrar
    información técnica al usuario.
    """

    app.config[
        "PROPAGATE_EXCEPTIONS"
    ] = False

    @app.route(
        "/test-error-500"
    )
    def provocar_error_500():
        raise RuntimeError(
            "Error interno de prueba"
        )

    respuesta = client.get(
        "/test-error-500"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 500

    assert "500" in contenido

    assert (
        "No hemos podido completar "
        "la operación"
        in contenido
    )

    assert (
        "ERROR INTERNO"
        in contenido
    )

    # Nunca debemos mostrar al usuario
    # el detalle técnico de la excepción.
    assert (
        "Error interno de prueba"
        not in contenido
    )

    assert (
        "Traceback"
        not in contenido
    )


def test_error_500_genera_log_error(
    app,
    client,
    caplog,
):
    """
    Un error interno debe quedar registrado
    con nivel ERROR.
    """

    app.config[
        "PROPAGATE_EXCEPTIONS"
    ] = False

    @app.route(
        "/test-error-500-log"
    )
    def provocar_error_500_log():
        raise RuntimeError(
            "Error controlado para logging"
        )

    caplog.clear()

    with caplog.at_level(
        logging.ERROR,
        logger="backend",
    ):
        client.get(
            "/test-error-500-log"
        )

    assert (
        "Error interno del servidor "
        "durante GET /test-error-500-log."
        in caplog.text
    )