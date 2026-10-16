import sqlite3

from tests.conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)


def iniciar_sesion(client):
    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
    )


def obtener_empresa_principal(db_path):
    conexion = sqlite3.connect(db_path)

    empresa_id = conexion.execute("""
        SELECT id
        FROM empresas
        WHERE nombre = 'Informática MAIS S.L.'
    """).fetchone()[0]

    conexion.close()

    return empresa_id


def crear_segunda_empresa(db_path):
    conexion = sqlite3.connect(db_path)

    cursor = conexion.execute("""
        INSERT INTO empresas (
            nombre,
            nombre_comercial,
            pais,
            zona_horaria,
            activo,
            fecha_alta
        )
        VALUES (?, ?, ?, ?, 1, ?)
    """, (
        "Empresa Dos S.L.",
        "Empresa Dos",
        "ES",
        "Europe/Madrid",
        "2026-10-15T00:00:00+00:00",
    ))

    empresa_id = cursor.lastrowid

    conexion.commit()
    conexion.close()

    return empresa_id


def crear_empleado_otra_empresa(
    db_path,
    empresa_id,
    nombre="Empleado Empresa Dos",
):
    conexion = sqlite3.connect(db_path)

    cursor = conexion.execute("""
        INSERT INTO empleados (
            nombre,
            activo,
            empresa_id
        )
        VALUES (?, 1, ?)
    """, (
        nombre,
        empresa_id,
    ))

    empleado_id = cursor.lastrowid

    conexion.commit()
    conexion.close()

    return empleado_id


def test_login_guarda_empresa_en_sesion(
    client,
    db_path,
):
    empresa_id = obtener_empresa_principal(
        db_path
    )

    respuesta = iniciar_sesion(
        client
    )

    assert respuesta.status_code in (
        302,
        303,
    )

    with client.session_transaction() as sesion:
        assert sesion["admin_id"]
        assert sesion["empresa_id"] == empresa_id


def test_listado_solo_muestra_empleados_empresa_actual(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/empleados"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Empleado Test" in contenido

    assert (
        "Empleado Empresa Dos"
        not in contenido
    )


def test_nuevo_empleado_pertenece_empresa_actual(
    client,
    db_path,
):
    empresa_id = obtener_empresa_principal(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/empleados/nuevo",
        data={
            "nombre": "Nuevo Empleado MAHORA",
        },
    )

    assert respuesta.status_code in (
        302,
        303,
    )

    conexion = sqlite3.connect(db_path)

    empleado = conexion.execute("""
        SELECT
            nombre,
            empresa_id
        FROM empleados
        WHERE nombre = ?
    """, (
        "Nuevo Empleado MAHORA",
    )).fetchone()

    conexion.close()

    assert empleado is not None
    assert empleado[1] == empresa_id


def test_no_puede_cambiar_estado_empleado_otra_empresa(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    empleado_id = crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    iniciar_sesion(
        client
    )

    client.post(
        (
            "/admin/empleados/"
            f"{empleado_id}/estado"
        )
    )

    conexion = sqlite3.connect(db_path)

    activo = conexion.execute("""
        SELECT activo
        FROM empleados
        WHERE id = ?
    """, (
        empleado_id,
    )).fetchone()[0]

    conexion.close()

    assert activo == 1


def test_no_puede_editar_empleado_otra_empresa(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    empleado_id = crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    iniciar_sesion(
        client
    )

    client.post(
        (
            "/admin/empleados/"
            f"{empleado_id}/editar"
        ),
        data={
            "nombre": "Nombre Manipulado",
        },
    )

    conexion = sqlite3.connect(db_path)

    nombre = conexion.execute("""
        SELECT nombre
        FROM empleados
        WHERE id = ?
    """, (
        empleado_id,
    )).fetchone()[0]

    conexion.close()

    assert nombre == "Empleado Empresa Dos"


def test_no_puede_ver_passkeys_empleado_otra_empresa(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    empleado_id = crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        (
            "/admin/empleados/"
            f"{empleado_id}/passkeys"
        ),
        follow_redirects=False,
    )

    assert respuesta.status_code in (
        302,
        303,
        403,
        404,
    )

    if respuesta.status_code in (
        302,
        303,
    ):
        assert (
            respuesta.headers["Location"]
            .endswith("/admin/empleados")
        )


def test_no_puede_autorizar_passkey_empleado_otra_empresa(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    empleado_id = crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        (
            "/admin/empleados/"
            f"{empleado_id}/passkey/autorizar"
        ),
        follow_redirects=False,
    )

    assert respuesta.status_code in (
        302,
        303,
        403,
        404,
    )

    conexion = sqlite3.connect(db_path)

    autorizaciones = conexion.execute("""
        SELECT COUNT(*)
        FROM autorizaciones_webauthn
        WHERE empleado_id = ?
    """, (
        empleado_id,
    )).fetchone()[0]

    conexion.close()

    assert autorizaciones == 0
    
def test_no_puede_revocar_passkey_empleado_otra_empresa(
    client,
    db_path,
):
    empresa_dos_id = crear_segunda_empresa(
        db_path
    )

    empleado_id = crear_empleado_otra_empresa(
        db_path,
        empresa_dos_id,
    )

    conexion = sqlite3.connect(
        db_path
    )

    cursor = conexion.execute("""
        INSERT INTO credenciales_webauthn (
            empleado_id,
            credential_id,
            public_key,
            sign_count,
            nombre_dispositivo,
            fecha_registro,
            activo
        )
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (
        empleado_id,
        "credencial-empresa-dos",
        "clave-publica-test",
        0,
        "Passkey Empresa Dos",
        "2026-10-15 10:00:00",
    ))

    credencial_id = cursor.lastrowid

    conexion.commit()
    conexion.close()

    iniciar_sesion(
        client
    )

    client.post(
        (
            "/admin/empleados/"
            f"{empleado_id}/passkeys/"
            f"{credencial_id}/revocar"
        ),
        follow_redirects=False,
    )

    conexion = sqlite3.connect(
        db_path
    )

    activo = conexion.execute("""
        SELECT activo
        FROM credenciales_webauthn
        WHERE id = ?
    """, (
        credencial_id,
    )).fetchone()[0]

    conexion.close()

    # La passkey pertenece a otra empresa,
    # por lo que MAHORA no debe modificarla.
    assert activo == 1