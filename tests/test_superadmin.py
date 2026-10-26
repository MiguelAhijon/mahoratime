from backend.services.superadmin_service import (
    crear_superadministrador,
    obtener_detalle_empresa,
)


EMAIL_SUPERADMIN_PRUEBA = "owner@mahoratime.test"
PASSWORD_SUPERADMIN_PRUEBA = "ClaveGlobal!2026"


def crear_superadmin_prueba(app):

    from backend.database import conectar_db

    with app.app_context():

        conexion = conectar_db()

        try:

            return crear_superadministrador(
                conexion,
                "mahora-owner",
                PASSWORD_SUPERADMIN_PRUEBA,
                email=EMAIL_SUPERADMIN_PRUEBA,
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

        sesion[
            "admin_id"
        ] = 1

        sesion[
            "empresa_id"
        ] = 1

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
            "email": EMAIL_SUPERADMIN_PRUEBA,
            "password": "incorrecta",
        },
    )

    assert respuesta.status_code == 200

    assert (
        b"Correo electr"
        in respuesta.data
    )

    assert (
        b"contrase"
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
            "email": EMAIL_SUPERADMIN_PRUEBA,
            "password": PASSWORD_SUPERADMIN_PRUEBA,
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


def test_detalle_empresa_requiere_superadmin(
    app,
    client,
):

    respuesta = client.get(
        "/mahora/empresas/1",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert (
        "/mahora/login"
        in respuesta.headers["Location"]
    )


def test_superadmin_puede_ver_detalle_empresa(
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
        "/mahora/empresas/1"
    )

    assert respuesta.status_code == 200


def test_detalle_empresa_inexistente_devuelve_404(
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
        "/mahora/empresas/999999"
    )

    assert respuesta.status_code == 404


def test_metricas_detalle_empresa_pertenecen_al_tenant(
    app,
):

    from backend.database import conectar_db

    with app.app_context():

        conexion = conectar_db()

        try:

            empresa = (
                obtener_detalle_empresa(
                    conexion,
                    1,
                )
            )

            assert empresa is not None

            empleados_reales = (
                conexion.execute("""
                    SELECT COUNT(*)
                    FROM empleados
                    WHERE empresa_id = ?
                """, (
                    1,
                )).fetchone()[0]
            )

            admins_reales = (
                conexion.execute("""
                    SELECT COUNT(*)
                    FROM administradores
                    WHERE empresa_id = ?
                """, (
                    1,
                )).fetchone()[0]
            )

            fichajes_reales = (
                conexion.execute("""
                    SELECT COUNT(*)
                    FROM fichajes f

                    INNER JOIN empleados e
                        ON e.id = f.empleado_id

                    WHERE e.empresa_id = ?
                """, (
                    1,
                )).fetchone()[0]
            )

            terminales_reales = (
                conexion.execute("""
                    SELECT COUNT(*)
                    FROM terminales
                    WHERE empresa_id = ?
                """, (
                    1,
                )).fetchone()[0]
            )

            assert (
                empresa["total_empleados"]
                == empleados_reales
            )

            assert (
                empresa[
                    "total_administradores"
                ]
                == admins_reales
            )

            assert (
                empresa["total_fichajes"]
                == fichajes_reales
            )

            assert (
                empresa["total_terminales"]
                == terminales_reales
            )

        finally:

            conexion.close()


def test_suscripciones_requiere_superadmin(
    client,
):

    respuesta = client.get(
        "/mahora/suscripciones",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert (
        "/mahora/login"
        in respuesta.headers["Location"]
    )


def test_superadmin_puede_ver_suscripciones(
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
        "/mahora/suscripciones"
    )

    assert respuesta.status_code == 200

    assert (
        b"Suscripciones"
        in respuesta.data
    )


def test_suscripcion_inexistente_devuelve_404(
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
        "/mahora/suscripciones/999999"
    )

    assert respuesta.status_code == 404