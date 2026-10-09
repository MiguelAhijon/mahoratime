import sqlite3


FIRMA_TEST = "data:image/png;base64,FIRMA_TEST"


def obtener_fichajes(db_path):
    """
    Devuelve todos los fichajes de la BD temporal.
    """

    conexion = sqlite3.connect(
        db_path
    )

    fichajes = conexion.execute("""
        SELECT
            empleado_id,
            tipo,
            modalidad
        FROM fichajes
        ORDER BY id
    """).fetchall()

    conexion.close()

    return fichajes


def test_pagina_inicio_carga_correctamente(
    client,
    db_path,
):
    """
    Comprueba que la pantalla principal muestra
    empleados activos y oculta los inactivos.
    """

    respuesta = client.get("/")

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Empleado Test" in contenido
    assert "Empleado Inactivo" not in contenido

    conexion = sqlite3.connect(
        db_path
    )

    empleados = conexion.execute("""
        SELECT nombre
        FROM empleados
        ORDER BY id
    """).fetchall()

    conexion.close()

    assert empleados == [
        ("Empleado Test",),
        ("Empleado Inactivo",),
    ]


def test_no_permite_fichar_sin_empleado(
    client,
    db_path,
):
    """
    No debe registrarse un fichaje
    si no se selecciona empleado.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "presencial",
        },
        follow_redirects=True,
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Debes seleccionar un empleado."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_tipo_invalido(
    client,
    db_path,
):
    """
    Solo se admiten movimientos
    de entrada o salida.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "otro",
            "firma": FIRMA_TEST,
            "modalidad": "presencial",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "El tipo de fichaje no es válido."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_fichar_sin_firma(
    client,
    db_path,
):
    """
    La firma es obligatoria.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "entrada",
            "firma": "",
            "modalidad": "presencial",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Debes firmar antes de realizar el fichaje."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_empleado_inactivo(
    client,
    db_path,
):
    """
    Un empleado inactivo no puede fichar.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "2",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "presencial",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "El empleado seleccionado no existe "
        "o está inactivo."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_salida_sin_entrada(
    client,
    db_path,
):
    """
    No puede existir una salida
    sin una entrada anterior.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "salida",
            "firma": FIRMA_TEST,
            "modalidad": "",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "No puedes registrar una salida "
        "sin una entrada previa."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_registra_entrada_correctamente(
    client,
    db_path,
):
    """
    Una entrada válida debe almacenarse
    correctamente.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "presencial",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Entrada de Empleado Test registrada"
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == [
        (
            1,
            "entrada",
            "presencial",
        )
    ]


def test_no_permite_doble_entrada(
    client,
    db_path,
):
    """
    No deben registrarse dos entradas
    consecutivas.
    """

    datos = {
        "empleado": "1",
        "tipo": "entrada",
        "firma": FIRMA_TEST,
        "modalidad": "presencial",
    }

    client.post(
        "/fichar",
        data=datos,
    )

    respuesta = client.post(
        "/fichar",
        data=datos,
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Ya existe una entrada abierta "
        "para este empleado."
        in contenido
    )

    assert len(
        obtener_fichajes(db_path)
    ) == 1


def test_registra_salida_correctamente(
    client,
    db_path,
):
    """
    Una salida válida debe cerrar
    una entrada existente.
    """

    client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "teletrabajo",
        },
    )

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "salida",
            "firma": FIRMA_TEST,
            "modalidad": "",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Salida de Empleado Test registrada"
        in contenido
    )

    fichajes = obtener_fichajes(
        db_path
    )

    assert fichajes == [
        (
            1,
            "entrada",
            "teletrabajo",
        ),
        (
            1,
            "salida",
            "teletrabajo",
        ),
    ]


def test_no_permite_doble_salida(
    client,
    db_path,
):
    """
    No deben registrarse dos salidas
    consecutivas.
    """

    client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "presencial",
        },
    )

    client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "salida",
            "firma": FIRMA_TEST,
        },
    )

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "salida",
            "firma": FIRMA_TEST,
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "No puedes registrar dos salidas consecutivas."
        in contenido
    )

    assert len(
        obtener_fichajes(db_path)
    ) == 2


def test_modalidad_obligatoria_en_entrada(
    client,
    db_path,
):
    """
    Toda entrada debe indicar
    una modalidad válida.
    """

    respuesta = client.post(
        "/fichar",
        data={
            "empleado": "1",
            "tipo": "entrada",
            "firma": FIRMA_TEST,
            "modalidad": "",
        },
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Debes seleccionar si trabajas "
        "presencialmente o mediante teletrabajo."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []