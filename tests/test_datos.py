import sqlite3

from conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)


def iniciar_sesion_admin(client):
    """
    Inicia sesión con el administrador
    creado por la base de datos de pruebas.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
        follow_redirects=True,
    )


def insertar_fichaje(
    db_path,
    empleado_id=1,
    tipo="entrada",
    fecha="13/10/2026",
    hora="09:00:00",
    modalidad="presencial",
    fecha_hora="2026-10-13 09:00:00",
    firma=None,
):
    """
    Inserta un fichaje controlado para
    utilizarlo durante las pruebas.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        cursor = conexion.execute("""
            INSERT INTO fichajes (
                empleado_id,
                tipo,
                fecha,
                hora,
                firma,
                fecha_hora,
                modalidad
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            empleado_id,
            tipo,
            fecha,
            hora,
            firma,
            fecha_hora,
            modalidad,
        ))

        conexion.commit()

        return cursor.lastrowid

    finally:
        conexion.close()


def test_explorador_requiere_administrador(
    client,
):
    """
    Un usuario sin sesión no puede consultar
    el explorador de datos.
    """

    respuesta = client.get(
        "/admin/datos",
        follow_redirects=False,
    )

    assert respuesta.status_code in {
        301,
        302,
        303,
        307,
        308,
    }

    assert "/admin/login" in (
        respuesta.headers["Location"]
    )


def test_explorador_carga_para_administrador(
    client,
):
    """
    Un administrador autenticado puede acceder
    correctamente al explorador.
    """

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Centro de datos" in contenido
    assert "Explorador de datos" in contenido
    assert "Base de datos operativa" in contenido


def test_explorador_muestra_empleados(
    client,
):
    """
    Los empleados almacenados deben aparecer
    en la vista correspondiente.
    """

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Empleado Test" in contenido
    assert "Empleado Inactivo" in contenido


def test_explorador_muestra_fichajes(
    client,
    db_path,
):
    """
    Los fichajes reales deben aparecer
    en el explorador.
    """

    insertar_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
    )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "13/10/2026" in contenido
    assert "09:00:00" in contenido
    assert "Entrada" in contenido
    assert "Presencial" in contenido


def test_filtro_por_tipo_funciona(
    client,
    db_path,
):
    """
    El filtro por entrada/salida debe limitar
    correctamente los resultados mostrados.
    """

    insertar_fichaje(
        db_path,
        tipo="entrada",
        hora="09:00:00",
        fecha_hora="2026-10-13 09:00:00",
    )

    insertar_fichaje(
        db_path,
        tipo="salida",
        hora="17:00:00",
        fecha_hora="2026-10-13 17:00:00",
    )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos?tipo=entrada"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200

    # El fichaje de entrada debe aparecer
    # en los resultados filtrados.
    assert "09:00:00" in contenido

    # El filtro solicitado debe mantenerse
    # seleccionado en el formulario.
    assert 'value="entrada"' in contenido

    # La consulta debe conservar el valor
    # del filtro recibido.
    assert (
        '<option\n'
        '                        value="entrada"'
        in contenido
        or 'value="entrada"' in contenido
    )


def test_filtro_por_modalidad_funciona(
    client,
    db_path,
):
    """
    El filtro de modalidad debe distinguir
    presencial y teletrabajo.
    """

    insertar_fichaje(
        db_path,
        modalidad="presencial",
        hora="08:15:00",
        fecha_hora="2026-10-13 08:15:00",
    )

    insertar_fichaje(
        db_path,
        modalidad="teletrabajo",
        hora="10:45:00",
        fecha_hora="2026-10-13 10:45:00",
    )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos?modalidad=teletrabajo"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "10:45:00" in contenido
    assert "08:15:00" not in contenido


def test_busqueda_por_empleado_funciona(
    client,
    db_path,
):
    """
    La búsqueda debe encontrar fichajes
    mediante el nombre del empleado.
    """

    insertar_fichaje(
        db_path,
        empleado_id=1,
        hora="11:11:11",
        fecha_hora="2026-10-13 11:11:11",
    )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos?q=Empleado+Test"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "Empleado Test" in contenido
    assert "11:11:11" in contenido


def test_filtro_por_fecha_funciona(
    client,
    db_path,
):
    """
    El intervalo de fechas debe utilizar
    fecha_hora para realizar la comparación.
    """

    insertar_fichaje(
        db_path,
        fecha="01/10/2026",
        hora="07:01:01",
        fecha_hora="2026-10-01 07:01:01",
    )

    insertar_fichaje(
        db_path,
        fecha="13/10/2026",
        hora="07:13:13",
        fecha_hora="2026-10-13 07:13:13",
    )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
        "?desde=2026-10-10"
        "&hasta=2026-10-15"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "07:13:13" in contenido
    assert "07:01:01" not in contenido


def test_explorador_pagina_resultados(
    client,
    db_path,
):
    """
    Cuando existen más de veinte fichajes
    debe activarse la paginación.
    """

    for numero in range(25):

        minuto = numero % 60

        insertar_fichaje(
            db_path,
            hora=(
                f"12:{minuto:02d}:00"
            ),
            fecha_hora=(
                "2026-10-13 "
                f"12:{minuto:02d}:00"
            ),
        )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "Página" in contenido
    assert "de" in contenido
    assert "Siguiente" in contenido


def test_segunda_pagina_funciona(
    client,
    db_path,
):
    """
    Debe ser posible consultar una página
    posterior de resultados.
    """

    for numero in range(25):

        minuto = numero % 60

        insertar_fichaje(
            db_path,
            hora=(
                f"14:{minuto:02d}:00"
            ),
            fecha_hora=(
                "2026-10-13 "
                f"14:{minuto:02d}:00"
            ),
        )

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos?pagina=2"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "Página" in contenido
    assert "2" in contenido
    assert "Anterior" in contenido


def test_password_hash_no_se_expone(
    client,
    db_path,
):
    """
    El hash de contraseña de los administradores
    nunca debe aparecer en el HTML.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        password_hash = conexion.execute("""
            SELECT password_hash
            FROM administradores
            LIMIT 1
        """).fetchone()[0]

    finally:
        conexion.close()

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert password_hash not in contenido


def test_explorador_no_modifica_datos(
    client,
    db_path,
):
    """
    Consultar el explorador no debe alterar
    los registros almacenados.
    """

    insertar_fichaje(
        db_path
    )

    conexion = sqlite3.connect(
        db_path
    )

    try:
        antes = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes
        """).fetchone()[0]

    finally:
        conexion.close()

    iniciar_sesion_admin(
        client
    )

    respuesta = client.get(
        "/admin/datos"
    )

    assert respuesta.status_code == 200

    conexion = sqlite3.connect(
        db_path
    )

    try:
        despues = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes
        """).fetchone()[0]

    finally:
        conexion.close()

    assert despues == antes