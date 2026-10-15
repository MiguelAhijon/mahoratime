import sqlite3
from datetime import datetime, timedelta


# ============================================================
# HELPERS
# ============================================================

def crear_passkey_test(
    db_path,
    empleado_id=1,
    activa=1,
):
    """
    Crea una credencial WebAuthn ficticia.

    No necesitamos una passkey criptográficamente válida
    porque estos tests comprueban la creación y consulta
    de solicitudes del terminal, no la verificación WebAuthn.
    """

    conexion = sqlite3.connect(
        db_path
    )

    credential_id = (
        f"credential-terminal-test-"
        f"{empleado_id}-{activa}"
    )

    conexion.execute("""
        INSERT INTO credenciales_webauthn (
            empleado_id,
            credential_id,
            public_key,
            sign_count,
            nombre_dispositivo,
            fecha_registro,
            ultimo_uso,
            activo
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        empleado_id,
        credential_id,
        "public-key-test",
        0,
        "Passkey de prueba",
        datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        None,
        activa,
    ))

    conexion.commit()
    conexion.close()


def obtener_desafio(
    db_path,
    token,
):
    conexion = sqlite3.connect(
        db_path
    )

    desafio = conexion.execute("""
        SELECT
            token,
            empleado_id,
            tipo,
            modalidad,
            fecha_creacion,
            fecha_expiracion,
            usado,
            origen,
            challenge,
            verificado,
            credential_id
        FROM desafios_fichaje
        WHERE token = ?
    """, (
        token,
    )).fetchone()

    conexion.close()

    return desafio


# ============================================================
# CREACIÓN DE SOLICITUDES
# ============================================================

def test_terminal_crea_desafio_entrada(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["ok"] is True
    assert datos["token"]
    assert datos["empleado"]["id"] == 1
    assert (
        datos["empleado"]["nombre"]
        == "Empleado Test"
    )
    assert datos["tipo"] == "entrada"
    assert datos["modalidad"] == "presencial"
    assert datos["expira_en_segundos"] == 180

    desafio = obtener_desafio(
        db_path,
        datos["token"],
    )

    assert desafio is not None
    assert desafio[1] == 1
    assert desafio[2] == "entrada"
    assert desafio[3] == "presencial"
    assert desafio[6] == 0
    assert desafio[7] == "terminal"
    assert desafio[8] is None
    assert desafio[9] == 0
    assert desafio[10] is None


def test_terminal_crea_desafio_teletrabajo(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "teletrabajo",
        },
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["modalidad"] == "teletrabajo"

    desafio = obtener_desafio(
        db_path,
        datos["token"],
    )

    assert desafio[3] == "teletrabajo"
    assert desafio[7] == "terminal"


def test_terminal_crea_desafio_salida_sin_modalidad(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "salida",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["tipo"] == "salida"
    assert datos["modalidad"] is None

    desafio = obtener_desafio(
        db_path,
        datos["token"],
    )

    assert desafio[2] == "salida"
    assert desafio[3] is None
    assert desafio[7] == "terminal"


def test_terminal_genera_tokens_distintos(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta_1 = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    respuesta_2 = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta_1.status_code == 200
    assert respuesta_2.status_code == 200

    token_1 = respuesta_1.get_json()["token"]
    token_2 = respuesta_2.get_json()["token"]

    assert token_1 != token_2


# ============================================================
# VALIDACIONES
# ============================================================

def test_terminal_rechaza_empleado_invalido(
    client,
):
    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": "abc",
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 400

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_empleado_inexistente(
    client,
):
    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 99999,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 404

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_empleado_inactivo(
    client,
    db_path,
):
    crear_passkey_test(
        db_path,
        empleado_id=2,
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 2,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 403

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_empleado_sin_passkey(
    client,
):
    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 409

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_empleado_solo_con_passkey_revocada(
    client,
    db_path,
):
    crear_passkey_test(
        db_path,
        activa=0,
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 409

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_tipo_invalido(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "pausa",
            "modalidad": "presencial",
        },
    )

    assert respuesta.status_code == 400

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_entrada_sin_modalidad(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
        },
    )

    assert respuesta.status_code == 400

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_terminal_rechaza_modalidad_invalida(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "hibrido",
        },
    )

    assert respuesta.status_code == 400

    datos = respuesta.get_json()

    assert datos["ok"] is False


# ============================================================
# ESTADO DE LA SOLICITUD
# ============================================================

def test_terminal_estado_inicial_pendiente(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    creacion = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    token = creacion.get_json()["token"]

    respuesta = client.get(
        f"/terminal/desafio/{token}/estado"
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["ok"] is True
    assert datos["estado"] == "pendiente"
    assert datos["verificado"] is False
    assert datos["usado"] is False
    assert datos["empleado"]["id"] == 1
    assert (
        datos["empleado"]["nombre"]
        == "Empleado Test"
    )


def test_terminal_estado_verificado(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    creacion = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    token = creacion.get_json()["token"]

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        UPDATE desafios_fichaje
        SET
            verificado = 1,
            credential_id = ?
        WHERE token = ?
    """, (
        "credential-terminal-test-1-1",
        token,
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.get(
        f"/terminal/desafio/{token}/estado"
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["estado"] == "verificado"
    assert datos["verificado"] is True
    assert datos["usado"] is False


def test_terminal_estado_usado(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    creacion = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    token = creacion.get_json()["token"]

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        UPDATE desafios_fichaje
        SET
            verificado = 1,
            usado = 1,
            credential_id = ?
        WHERE token = ?
    """, (
        "credential-terminal-test-1-1",
        token,
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.get(
        f"/terminal/desafio/{token}/estado"
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["estado"] == "usado"
    assert datos["verificado"] is True
    assert datos["usado"] is True


def test_terminal_estado_caducado(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    creacion = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",
        },
    )

    token = creacion.get_json()["token"]

    fecha_pasada = (
        datetime.now()
        - timedelta(minutes=1)
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        UPDATE desafios_fichaje
        SET fecha_expiracion = ?
        WHERE token = ?
    """, (
        fecha_pasada,
        token,
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.get(
        f"/terminal/desafio/{token}/estado"
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["estado"] == "caducado"
    assert datos["verificado"] is False
    assert datos["usado"] is False


def test_terminal_estado_token_inexistente(
    client,
):
    respuesta = client.get(
        "/terminal/desafio/token-que-no-existe/estado"
    )

    assert respuesta.status_code == 404

    datos = respuesta.get_json()

    assert datos["ok"] is False


# ============================================================
# SEGURIDAD DEL ORIGEN
# ============================================================

def test_terminal_fuerza_origen_terminal(
    client,
    db_path,
):
    crear_passkey_test(
        db_path
    )

    respuesta = client.post(
        "/terminal/desafio",
        json={
            "empleado_id": 1,
            "tipo": "entrada",
            "modalidad": "presencial",

            # Intentamos engañar al servidor.
            "origen": "dispositivo_personal",
        },
    )

    assert respuesta.status_code == 200

    token = respuesta.get_json()["token"]

    desafio = obtener_desafio(
        db_path,
        token,
    )

    assert desafio[7] == "terminal"


def test_estado_terminal_no_acepta_desafio_personal(
    client,
    db_path,
):
    ahora = datetime.now()

    conexion = sqlite3.connect(
        db_path
    )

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
            ?, ?, ?, ?, ?, ?,
            0, NULL, ?,
            NULL, 0, NULL, NULL
        )
    """, (
        "token-personal-test",
        1,
        "entrada",
        "presencial",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=3)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "dispositivo_personal",
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.get(
        "/terminal/desafio/"
        "token-personal-test/estado"
    )

    assert respuesta.status_code == 404

    datos = respuesta.get_json()

    assert datos["ok"] is False
    # ============================================================
# PÁGINA DEL TERMINAL
# ============================================================

def test_pagina_terminal_carga_correctamente(
    client,
):
    respuesta = client.get(
        "/terminal"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Terminal compartido" in contenido
    assert "Empleado Test" in contenido


def test_pagina_terminal_no_muestra_empleados_inactivos(
    client,
):
    respuesta = client.get(
        "/terminal"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert "Empleado Test" in contenido
    assert "Empleado Inactivo" not in contenido


def test_pagina_terminal_muestra_estado_ultimo_fichaje(
    client,
    db_path,
):
    import sqlite3

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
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
        1,
        "entrada",
        "14/10/2026",
        "12:00:00",
        "firma-test",
        "2026-10-14 12:00:00",
        "presencial",
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.get(
        "/terminal"
    )

    assert respuesta.status_code == 200

    contenido = respuesta.get_data(
        as_text=True
    )

    assert (
        'data-ultimo-tipo="entrada"'
        in contenido
    )

    assert (
        'data-modalidad="presencial"'
        in contenido
    )