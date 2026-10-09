import logging
import sqlite3

from werkzeug.security import check_password_hash

from conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)


PASSWORD_NUEVA = "NuevaPassword456"


def iniciar_sesion(client):
    """
    Inicia sesión con el administrador ficticio
    utilizado exclusivamente durante los tests.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )


def test_login_carga_correctamente(client):
    """
    La página de inicio de sesión debe
    estar disponible sin autenticación.
    """

    respuesta = client.get(
        "/admin/login"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Acceso protegido" in contenido
    assert "Volver al fichaje" in contenido


def test_admin_protegido_sin_sesion(client):
    """
    Un usuario sin sesión no debe poder
    acceder directamente al panel.
    """

    respuesta = client.get(
        "/admin",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_login_incorrecto_no_crea_sesion(client):
    """
    Una contraseña incorrecta debe impedir
    la autenticación.
    """

    respuesta = client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": "PasswordIncorrecta",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Usuario o contraseña incorrectos."
        in contenido
    )

    with client.session_transaction() as sesion:
        assert "admin_id" not in sesion


def test_login_correcto_crea_sesion(client):
    """
    Las credenciales correctas deben crear
    una sesión de administrador.
    """

    respuesta = iniciar_sesion(
        client
    )

    assert respuesta.status_code == 200

    with client.session_transaction() as sesion:
        assert sesion.get("admin_id") == 1


def test_admin_accesible_con_sesion(client):
    """
    Después del login debe ser posible
    acceder al panel de administración.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin"
    )

    assert respuesta.status_code == 200


def test_logout_elimina_sesion(client):
    """
    El cierre de sesión debe eliminar
    la autenticación del administrador.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/logout",
        follow_redirects=True,
    )

    assert respuesta.status_code == 200

    with client.session_transaction() as sesion:
        assert "admin_id" not in sesion


def test_logout_no_admite_get(client):
    """
    El logout debe realizarse mediante POST,
    no mediante una petición GET.
    """

    respuesta = client.get(
        "/admin/logout"
    )

    assert respuesta.status_code == 405


def test_cambiar_password_requiere_sesion(client):
    """
    Un usuario no autenticado no puede
    acceder al cambio de contraseña.
    """

    respuesta = client.get(
        "/admin/cambiar-password",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_rechaza_password_actual_incorrecta(
    client,
    db_path,
):
    """
    No debe cambiarse la contraseña si
    la contraseña actual es incorrecta.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": "Incorrecta123",
            "password_nueva": PASSWORD_NUEVA,
            "password_confirmacion": PASSWORD_NUEVA,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La contraseña actual no es correcta."
        in contenido
    )

    conexion = sqlite3.connect(
        db_path
    )

    hash_guardado = conexion.execute("""
        SELECT password_hash
        FROM administradores
        WHERE id = 1
    """).fetchone()[0]

    conexion.close()

    assert check_password_hash(
        hash_guardado,
        ADMIN_TEST_PASSWORD,
    )


def test_rechaza_passwords_que_no_coinciden(
    client,
):
    """
    Las dos nuevas contraseñas
    deben coincidir.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": PASSWORD_NUEVA,
            "password_confirmacion": "OtraPassword789",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Las nuevas contraseñas no coinciden."
        in contenido
    )


def test_rechaza_password_demasiado_corta(
    client,
):
    """
    La nueva contraseña debe tener
    al menos diez caracteres.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": "Abc123",
            "password_confirmacion": "Abc123",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "al menos 10 caracteres"
        in contenido
    )


def test_rechaza_password_sin_mayuscula(
    client,
):
    """
    La nueva contraseña debe contener
    al menos una mayúscula.
    """

    iniciar_sesion(
        client
    )

    password = "password12345"

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": password,
            "password_confirmacion": password,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "al menos una letra mayúscula"
        in contenido
    )


def test_rechaza_password_sin_minuscula(
    client,
):
    """
    La nueva contraseña debe contener
    al menos una minúscula.
    """

    iniciar_sesion(
        client
    )

    password = "PASSWORD12345"

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": password,
            "password_confirmacion": password,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "al menos una letra minúscula"
        in contenido
    )


def test_rechaza_password_sin_numero(
    client,
):
    """
    La nueva contraseña debe contener
    al menos un número.
    """

    iniciar_sesion(
        client
    )

    password = "PasswordNueva"

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": password,
            "password_confirmacion": password,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "al menos un número"
        in contenido
    )


def test_no_permite_reutilizar_password_actual(
    client,
):
    """
    La nueva contraseña no puede ser
    igual a la contraseña actual.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": ADMIN_TEST_PASSWORD,
            "password_confirmacion": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "debe ser diferente de la contraseña actual"
        in contenido
    )


def test_cambio_password_correcto(
    client,
    db_path,
):
    """
    Una contraseña válida debe almacenarse
    mediante hash y cerrar la sesión actual.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/cambiar-password",
        data={
            "password_actual": ADMIN_TEST_PASSWORD,
            "password_nueva": PASSWORD_NUEVA,
            "password_confirmacion": PASSWORD_NUEVA,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Contraseña actualizada correctamente."
        in contenido
    )

    with client.session_transaction() as sesion:
        assert "admin_id" not in sesion

    conexion = sqlite3.connect(
        db_path
    )

    hash_guardado = conexion.execute("""
        SELECT password_hash
        FROM administradores
        WHERE id = 1
    """).fetchone()[0]

    conexion.close()

    # La contraseña nunca debe almacenarse
    # directamente en la base de datos.
    assert hash_guardado != PASSWORD_NUEVA

    assert check_password_hash(
        hash_guardado,
        PASSWORD_NUEVA,
    )

    assert not check_password_hash(
        hash_guardado,
        ADMIN_TEST_PASSWORD,
    )


# ==================================================
# TESTS DE LOGGING
# ==================================================

def test_login_correcto_genera_log_info(
    client,
    caplog,
):
    """
    Un login correcto debe quedar registrado
    como un evento informativo.
    """

    with caplog.at_level(
        logging.INFO,
        logger="backend",
    ):
        iniciar_sesion(
            client
        )

    assert (
        "Inicio de sesión de administrador correcto."
        in caplog.text
    )


def test_login_incorrecto_genera_log_warning(
    client,
    caplog,
):
    """
    Un login incorrecto debe quedar registrado
    como una advertencia.
    """

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):
        client.post(
            "/admin/login",
            data={
                "usuario": ADMIN_TEST_USUARIO,
                "password": "PasswordIncorrecta",
            },
        )

    assert (
        "Intento de inicio de sesión "
        "de administrador incorrecto."
        in caplog.text
    )


def test_logout_genera_log_info(
    client,
    caplog,
):
    """
    El cierre de una sesión autenticada debe
    quedar registrado.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.INFO,
        logger="backend",
    ):
        client.post(
            "/admin/logout"
        )

    assert (
        "Sesión de administrador cerrada."
        in caplog.text
    )


def test_password_incorrecta_genera_log_warning(
    client,
    caplog,
):
    """
    Un intento de cambio de contraseña con
    la contraseña actual incorrecta debe
    quedar registrado como advertencia.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):
        client.post(
            "/admin/cambiar-password",
            data={
                "password_actual": "Incorrecta123",
                "password_nueva": PASSWORD_NUEVA,
                "password_confirmacion": PASSWORD_NUEVA,
            },
        )

    assert (
        "Intento fallido de cambio "
        "de contraseña"
        in caplog.text
    )


def test_cambio_password_genera_log_info(
    client,
    caplog,
):
    """
    Un cambio correcto de contraseña debe
    quedar registrado como evento informativo.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.INFO,
        logger="backend",
    ):
        client.post(
            "/admin/cambiar-password",
            data={
                "password_actual": ADMIN_TEST_PASSWORD,
                "password_nueva": PASSWORD_NUEVA,
                "password_confirmacion": PASSWORD_NUEVA,
            },
        )

    assert (
        "Contraseña de administrador "
        "modificada correctamente."
        in caplog.text
    )