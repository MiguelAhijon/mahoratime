import sqlite3
from datetime import datetime, timedelta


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


def crear_autorizacion_fichaje(
    db_path,
    empleado_id=1,
    tipo="entrada",
    modalidad="presencial",
    token=None,
    verificado=1,
    usado=0,
    minutos_expiracion=5,
    credential_id="credencial-test",
    origen="dispositivo_personal",
):
    """
    Crea directamente un desafío de fichaje para
    probar /fichar sin tener que ejecutar WebAuthn
    real durante los tests.
    """

    if token is None:
        token = (
            f"token-test-{empleado_id}-"
            f"{tipo}-{datetime.now().timestamp()}"
        )

    ahora = datetime.now()

    fecha_creacion = ahora.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    fecha_expiracion = (
        ahora
        + timedelta(
            minutes=minutos_expiracion
        )
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    fecha_verificacion = (
        fecha_creacion
        if verificado
        else None
    )

    fecha_uso = (
        fecha_creacion
        if usado
        else None
    )

    conexion = sqlite3.connect(
        db_path
    )

    try:
        conexion.execute("""
            INSERT INTO desafios_fichaje (
                token,
                empleado_id,
                tipo,
                modalidad,
                fecha_creacion,
                fecha_expiracion,
                usado,
                fecha_uso,
                origen,
                challenge,
                verificado,
                fecha_verificacion,
                credential_id
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?,
                NULL, ?, ?, ?
            )
        """, (
            token,
            empleado_id,
            tipo,
            modalidad,
            fecha_creacion,
            fecha_expiracion,
            usado,
            fecha_uso,
            origen,
            verificado,
            fecha_verificacion,
            (
                credential_id
                if verificado
                else None
            ),
        ))

        conexion.commit()

    finally:
        conexion.close()

    return token


def datos_fichaje(
    empleado="1",
    tipo="entrada",
    modalidad="presencial",
    firma=FIRMA_TEST,
    autorizacion=None,
):
    """
    Construye los datos enviados a /fichar.
    """

    datos = {
        "empleado": empleado,
        "tipo": tipo,
        "firma": firma,
        "modalidad": modalidad,
    }

    if autorizacion is not None:
        datos[
            "autorizacion_fichaje"
        ] = autorizacion

    return datos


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
        data=datos_fichaje(
            empleado="",
        ),
        follow_redirects=True,
    )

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
        data=datos_fichaje(
            tipo="otro",
        ),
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
    La firma continúa siendo obligatoria.
    """

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            firma="",
        ),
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


def test_no_permite_fichar_sin_autorizacion_webauthn(
    client,
    db_path,
):
    """
    Una firma por sí sola ya no permite fichar.
    Es obligatoria una identidad WebAuthn verificada.
    """

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Debes verificar tu identidad con tu passkey "
        "antes de realizar el fichaje."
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

    token = crear_autorizacion_fichaje(
        db_path,
        empleado_id=2,
        tipo="entrada",
        modalidad="presencial",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            empleado="2",
            autorizacion=token,
        ),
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

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="salida",
        modalidad=None,
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="salida",
            modalidad="",
            autorizacion=token,
        ),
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
    Una entrada válida y autenticada debe
    almacenarse correctamente.
    """

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token,
        ),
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

    token_1 = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
        token="token-entrada-1",
    )

    client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token_1,
        ),
    )

    token_2 = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
        token="token-entrada-2",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token_2,
        ),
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
    Una salida autenticada debe cerrar
    una entrada existente.
    """

    token_entrada = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="teletrabajo",
        token="token-entrada-teletrabajo",
    )

    client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="entrada",
            modalidad="teletrabajo",
            autorizacion=token_entrada,
        ),
    )

    token_salida = crear_autorizacion_fichaje(
        db_path,
        tipo="salida",
        modalidad=None,
        token="token-salida-teletrabajo",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="salida",
            modalidad="",
            autorizacion=token_salida,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "Salida de Empleado Test registrada"
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == [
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

    token_entrada = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
        token="token-doble-salida-entrada",
    )

    client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token_entrada,
        ),
    )

    token_salida_1 = crear_autorizacion_fichaje(
        db_path,
        tipo="salida",
        modalidad=None,
        token="token-doble-salida-1",
    )

    client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="salida",
            modalidad="",
            autorizacion=token_salida_1,
        ),
    )

    token_salida_2 = crear_autorizacion_fichaje(
        db_path,
        tipo="salida",
        modalidad=None,
        token="token-doble-salida-2",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="salida",
            modalidad="",
            autorizacion=token_salida_2,
        ),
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

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            modalidad="",
            autorizacion=token,
        ),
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


# ============================================================
# SEGURIDAD DE LA AUTORIZACIÓN DEL FICHAJE
# ============================================================


def test_no_permite_autorizacion_no_verificada(
    client,
    db_path,
):
    token = crear_autorizacion_fichaje(
        db_path,
        verificado=0,
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La identidad del empleado no ha sido verificada."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_autorizacion_de_otro_empleado(
    client,
    db_path,
):
    token = crear_autorizacion_fichaje(
        db_path,
        empleado_id=2,
        tipo="entrada",
        modalidad="presencial",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            empleado="1",
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La autorización no pertenece al empleado "
        "seleccionado."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_autorizacion_de_otro_tipo(
    client,
    db_path,
):
    token = crear_autorizacion_fichaje(
        db_path,
        tipo="salida",
        modalidad=None,
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            tipo="entrada",
            modalidad="presencial",
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La autorización no corresponde al tipo "
        "de fichaje solicitado."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_cambiar_modalidad_despues_de_autenticar(
    client,
    db_path,
):
    """
    Una autorización creada para presencial
    no puede reutilizarse como teletrabajo.
    """

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            modalidad="teletrabajo",
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La modalidad seleccionada no coincide "
        "con la autorización verificada."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_no_permite_autorizacion_caducada(
    client,
    db_path,
):
    token = crear_autorizacion_fichaje(
        db_path,
        minutos_expiracion=-5,
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La autorización de identidad ha caducado."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []


def test_fichaje_autenticado_guarda_auditoria(
    client,
    db_path,
):
    """
    Un fichaje WebAuthn debe quedar identificado
    como autenticado y con su origen.
    """

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
        origen="dispositivo_personal",
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    assert respuesta.status_code == 200

    conexion = sqlite3.connect(
        db_path
    )

    try:
        fichaje = conexion.execute("""
            SELECT
                empleado_id,
                tipo,
                modalidad,
                metodo_autenticacion,
                origen_fichaje,
                credencial_verificada
            FROM fichajes
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        desafio = conexion.execute("""
            SELECT
                usado,
                fecha_uso,
                verificado
            FROM desafios_fichaje
            WHERE token = ?
        """, (
            token,
        )).fetchone()

    finally:
        conexion.close()

    assert fichaje is not None

    assert fichaje == (
        1,
        "entrada",
        "presencial",
        "webauthn",
        "dispositivo_personal",
        1,
    )

    assert desafio is not None
    assert desafio[0] == 1
    assert desafio[1] is not None
    assert desafio[2] == 1


def test_autorizacion_no_se_puede_reutilizar(
    client,
    db_path,
):
    """
    El mismo token WebAuthn solo puede producir
    un fichaje.
    """

    token = crear_autorizacion_fichaje(
        db_path,
        tipo="entrada",
        modalidad="presencial",
    )

    datos = datos_fichaje(
        autorizacion=token,
    )

    primera_respuesta = client.post(
        "/fichar",
        data=datos,
        follow_redirects=True,
    )

    assert (
        "Entrada de Empleado Test registrada"
        in primera_respuesta.get_data(
            as_text=True
        )
    )

    assert len(
        obtener_fichajes(db_path)
    ) == 1

    segunda_respuesta = client.post(
        "/fichar",
        data=datos,
        follow_redirects=True,
    )

    contenido = segunda_respuesta.get_data(
        as_text=True
    )

    assert (
        "La autorización de identidad ya ha sido utilizada."
        in contenido
    )

    # Sigue existiendo exactamente un fichaje.
    assert len(
        obtener_fichajes(db_path)
    ) == 1


def test_autorizacion_usada_no_crea_fichaje(
    client,
    db_path,
):
    token = crear_autorizacion_fichaje(
        db_path,
        usado=1,
    )

    respuesta = client.post(
        "/fichar",
        data=datos_fichaje(
            autorizacion=token,
        ),
        follow_redirects=True,
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        "La autorización de identidad ya ha sido utilizada."
        in contenido
    )

    assert obtener_fichajes(
        db_path
    ) == []