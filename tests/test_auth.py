import logging
import sqlite3

from werkzeug.security import check_password_hash

from conftest import (
    ADMIN_TEST_EMAIL,
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)


PASSWORD_NUEVA = "NuevaPassword456"


# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

def iniciar_sesion(client):
    """
    Inicia sesión con el administrador ficticio
    utilizando el correo electrónico asociado
    a su empresa.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_EMAIL,
            "password": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )


# ==================================================
# LOGIN
# ==================================================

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

    assert "Administración" in contenido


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
            "usuario": ADMIN_TEST_EMAIL,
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
        assert "empresa_id" not in sesion


def test_email_inexistente_no_crea_sesion(client):
    """
    Un correo que no pertenece a ningún
    administrador no debe crear una sesión.
    """

    respuesta = client.post(
        "/admin/login",
        data={
            "usuario": "noexiste@mahoratime.test",
            "password": ADMIN_TEST_PASSWORD,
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
        assert "empresa_id" not in sesion


def test_login_correcto_crea_sesion(client):
    """
    Las credenciales correctas deben crear
    una sesión de administrador y asociarla
    a la empresa correspondiente.
    """

    respuesta = iniciar_sesion(
        client
    )

    assert respuesta.status_code == 200

    with client.session_transaction() as sesion:
        assert sesion.get("admin_id") == 1
        assert sesion.get("empresa_id") == 1


def test_login_email_no_distingue_mayusculas(client):
    """
    El correo electrónico debe compararse
    sin distinguir mayúsculas y minúsculas.
    """

    respuesta = client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_EMAIL.upper(),
            "password": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )

    assert respuesta.status_code == 200

    with client.session_transaction() as sesion:
        assert sesion.get("admin_id") == 1
        assert sesion.get("empresa_id") == 1


def test_login_empresa_inactiva_no_crea_sesion(
    client,
    db_path,
):
    """
    Un administrador no puede iniciar sesión
    si su empresa está desactivada.
    """

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        UPDATE empresas
        SET activo = 0
        WHERE id = 1
    """)

    conexion.commit()
    conexion.close()

    respuesta = client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_EMAIL,
            "password": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "El acceso de esta empresa no está "
        "disponible actualmente."
        in contenido
    )

    with client.session_transaction() as sesion:
        assert "admin_id" not in sesion
        assert "empresa_id" not in sesion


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


# ==================================================
# LOGOUT
# ==================================================

def test_logout_elimina_sesion(client):
    """
    El cierre de sesión debe eliminar
    completamente la autenticación.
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
        assert "empresa_id" not in sesion


def test_logout_no_admite_get(client):
    """
    El logout debe realizarse mediante POST,
    no mediante una petición GET.
    """

    respuesta = client.get(
        "/admin/logout"
    )

    assert respuesta.status_code == 405


# ==================================================
# CAMBIO DE CONTRASEÑA
# ==================================================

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


def test_cambiar_password_carga_correctamente(client):
    """
    Un administrador autenticado puede
    acceder al formulario.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/cambiar-password"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Cambiar contraseña" in contenido


def test_rechaza_password_actual_incorrecta(client):
    """
    La contraseña actual debe verificarse
    antes de permitir el cambio.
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


def test_rechaza_passwords_distintas(client):
    """
    La nueva contraseña y su confirmación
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
            "password_confirmacion": "OtraPassword456",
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


def test_rechaza_password_demasiado_corta(client):
    """
    La nueva contraseña debe tener
    al menos 10 caracteres.
    """

    iniciar_sesion(
        client
    )

    password = "Abc123"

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
        "al menos 10 caracteres"
        in contenido
    )


def test_rechaza_password_sin_mayuscula(client):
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


def test_rechaza_password_sin_minuscula(client):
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


def test_rechaza_password_sin_numero(client):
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


def test_no_permite_reutilizar_password_actual(client):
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

    # El cambio correcto obliga a cerrar la sesión administrativa.
    # La confirmación visual depende de cómo la plantilla de login
    # represente los mensajes flash, por lo que aquí validamos el
    # efecto de seguridad real: sesión cerrada + hash actualizado.
    assert respuesta.status_code == 200

    with client.session_transaction() as sesion:
        assert "admin_id" not in sesion
        assert "empresa_id" not in sesion

    conexion = sqlite3.connect(
        db_path
    )

    hash_guardado = conexion.execute("""
        SELECT password_hash
        FROM administradores
        WHERE id = 1
    """).fetchone()[0]

    conexion.close()

    # Nunca debe guardarse la contraseña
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
    como un evento informativo e identificar
    internamente la empresa.
    """

    with caplog.at_level(
        logging.INFO,
        logger="backend",
    ):
        iniciar_sesion(
            client
        )

    assert (
        "Inicio de sesión de administrador correcto "
        "para empresa_id=1."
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
                "usuario": ADMIN_TEST_EMAIL,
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
        "Intento fallido de cambio de contraseña: "
        "contraseña actual incorrecta."
        in caplog.text
    )