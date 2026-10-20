from backend.services.superadmin_service import (
    crear_superadministrador,
)


def crear_superadmin_prueba(
    app,
):
    from backend.database import conectar_db

    with app.app_context():

        conexion = conectar_db()

        try:

            return (
                crear_superadministrador(
                    conexion,
                    "mahora-owner",
                    "ClaveGlobal!2026",
                )
            )

        finally:

            conexion.close()


def iniciar_sesion_superadmin(
    cliente,
    superadmin_id,
):
    with cliente.session_transaction() as sesion:

        sesion.clear()

        sesion[
            "superadmin_id"
        ] = superadmin_id


def test_admin_empresa_no_accede_a_superadmin(
    app,
    client,
):

    with client.session_transaction() as sesion:

        sesion["admin_id"] = 1

        sesion["empresa_id"] = 1

    respuesta = client.get(
        "/mahora/empresas",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert (
        "/mahora/login"
        in respuesta.headers["Location"]
    )


def test_superadmin_puede_acceder_a_empresas(
    app,
    client,
):

    superadmin_id = (
        crear_superadmin_prueba(
            app
        )
    )

    iniciar_sesion_superadmin(
        client,
        superadmin_id,
    )

    respuesta = client.get(
        "/mahora/empresas"
    )

    assert respuesta.status_code == 200

    assert b"MAHORA" in respuesta.data


def test_login_superadmin_rechaza_password_incorrecta(
    app,
    client,
):

    crear_superadmin_prueba(
        app
    )

    respuesta = client.post(
        "/mahora/login",
        data={
            "usuario": "mahora-owner",
            "password": "incorrecta",
        },
    )

    assert respuesta.status_code == 200

    assert (
        b"Usuario o contrase"
        in respuesta.data
    )


def test_login_superadmin_crea_sesion_independiente(
    app,
    client,
):

    superadmin_id = (
        crear_superadmin_prueba(
            app
        )
    )

    respuesta = client.post(
        "/mahora/login",
        data={
            "usuario": "mahora-owner",
            "password": "ClaveGlobal!2026",
        },
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert (
        "/mahora/empresas"
        in respuesta.headers["Location"]
    )

    with client.session_transaction() as sesion:

        assert (
            sesion["superadmin_id"]
            == superadmin_id
        )

        assert (
            "admin_id"
            not in sesion
        )

        assert (
            "empresa_id"
            not in sesion
        )


def test_logout_superadmin_elimina_sesion(
    app,
    client,
):

    superadmin_id = (
        crear_superadmin_prueba(
            app
        )
    )

    iniciar_sesion_superadmin(
        client,
        superadmin_id,
    )

    respuesta = client.post(
        "/mahora/logout",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    with client.session_transaction() as sesion:

        assert (
            "superadmin_id"
            not in sesion
        )