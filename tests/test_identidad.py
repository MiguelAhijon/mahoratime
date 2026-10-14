import sqlite3

from backend.services.identidad_service import (
    crear_tablas_identidad,
    migrar_autorizaciones_webauthn,
    migrar_fichajes_identidad,
)


def obtener_columnas(
    conexion,
    tabla,
):
    """
    Devuelve los nombres de las columnas
    existentes en una tabla SQLite.
    """

    return {
        fila[1]
        for fila in conexion.execute(
            f"PRAGMA table_info({tabla})"
        ).fetchall()
    }


def test_crea_tabla_credenciales_webauthn(
    db_path,
):
    """
    La inicialización debe crear la tabla
    destinada a las credenciales WebAuthn.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        conexion.commit()

        tabla = conexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'credenciales_webauthn'
        """).fetchone()

        assert tabla is not None

    finally:
        conexion.close()


def test_crea_tabla_desafios_fichaje(
    db_path,
):
    """
    Debe crearse la tabla utilizada para
    los desafíos temporales de fichaje.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        conexion.commit()

        tabla = conexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'desafios_fichaje'
        """).fetchone()

        assert tabla is not None

    finally:
        conexion.close()


def test_credencial_pertenece_a_empleado(
    db_path,
):
    """
    La tabla de credenciales debe conservar
    la relación con el empleado.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        conexion.execute("""
            INSERT INTO credenciales_webauthn (
                empleado_id,
                credential_id,
                public_key,
                fecha_registro
            )
            VALUES (?, ?, ?, ?)
        """, (
            1,
            "credencial-test",
            "clave-publica-test",
            "2026-10-13 10:00:00",
        ))

        conexion.commit()

        credencial = conexion.execute("""
            SELECT
                empleado_id,
                credential_id
            FROM credenciales_webauthn
            WHERE credential_id = ?
        """, (
            "credencial-test",
        )).fetchone()

        assert credencial is not None
        assert credencial[0] == 1
        assert credencial[1] == "credencial-test"

    finally:
        conexion.close()


def test_migracion_anade_metodo_autenticacion(
    db_path,
):
    """
    La tabla fichajes debe incorporar
    el método de autenticación.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        columnas = obtener_columnas(
            conexion,
            "fichajes",
        )

        assert (
            "metodo_autenticacion"
            in columnas
        )

    finally:
        conexion.close()


def test_migracion_anade_origen_fichaje(
    db_path,
):
    """
    La tabla fichajes debe registrar
    el origen del movimiento.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        columnas = obtener_columnas(
            conexion,
            "fichajes",
        )

        assert (
            "origen_fichaje"
            in columnas
        )

    finally:
        conexion.close()


def test_migracion_anade_credencial_verificada(
    db_path,
):
    """
    Debe existir un indicador que permita
    distinguir fichajes autenticados.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        columnas = obtener_columnas(
            conexion,
            "fichajes",
        )

        assert (
            "credencial_verificada"
            in columnas
        )

    finally:
        conexion.close()


def test_fichajes_antiguos_se_conservan(
    db_path,
):
    """
    La migración no debe eliminar ni modificar
    los fichajes existentes.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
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
            "13/10/2026",
            "08:00:00",
            "firma-antigua",
            "2026-10-13 08:00:00",
            "presencial",
        ))

        conexion.commit()

        fichaje_id = (
            conexion.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]
        )

        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        fichaje = conexion.execute("""
            SELECT
                empleado_id,
                tipo,
                fecha,
                hora,
                firma,
                modalidad,
                credencial_verificada
            FROM fichajes
            WHERE id = ?
        """, (
            fichaje_id,
        )).fetchone()

        assert fichaje is not None

        assert fichaje[0] == 1
        assert fichaje[1] == "entrada"
        assert fichaje[2] == "13/10/2026"
        assert fichaje[3] == "08:00:00"
        assert fichaje[4] == "firma-antigua"
        assert fichaje[5] == "presencial"

        # Un fichaje anterior a la implantación
        # de WebAuthn no debe considerarse
        # automáticamente verificado.
        assert fichaje[6] == 0

    finally:
        conexion.close()


def test_migracion_es_idempotente(
    db_path,
):
    """
    Ejecutar la migración varias veces
    no debe provocar errores ni duplicar
    columnas.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        crear_tablas_identidad(
            conexion
        )

        migrar_fichajes_identidad(
            conexion
        )

        conexion.commit()

        columnas = obtener_columnas(
            conexion,
            "fichajes",
        )

        assert (
            "metodo_autenticacion"
            in columnas
        )

        assert (
            "origen_fichaje"
            in columnas
        )

        assert (
            "credencial_verificada"
            in columnas
        )

        tablas = conexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name IN (
                'credenciales_webauthn',
                'desafios_fichaje'
            )
        """).fetchall()

        assert len(tablas) == 2

    finally:
        conexion.close()


def test_credential_id_es_unico(
    db_path,
):
    """
    Una misma credencial WebAuthn no puede
    registrarse dos veces.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        datos = (
            1,
            "credencial-unica",
            "clave-publica",
            "2026-10-13 10:00:00",
        )

        conexion.execute("""
            INSERT INTO credenciales_webauthn (
                empleado_id,
                credential_id,
                public_key,
                fecha_registro
            )
            VALUES (?, ?, ?, ?)
        """, datos)

        conexion.commit()

        try:
            conexion.execute("""
                INSERT INTO credenciales_webauthn (
                    empleado_id,
                    credential_id,
                    public_key,
                    fecha_registro
                )
                VALUES (?, ?, ?, ?)
            """, datos)

            conexion.commit()

            duplicado_permitido = True

        except sqlite3.IntegrityError:
            conexion.rollback()
            duplicado_permitido = False

        assert duplicado_permitido is False

    finally:
        conexion.close()


def test_desafio_token_es_unico(
    db_path,
):
    """
    Los tokens utilizados por los desafíos
    temporales no pueden repetirse.
    """

    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        datos = (
            "token-temporal-test",
            1,
            "entrada",
            "presencial",
            "2026-10-13 10:00:00",
            "2026-10-13 10:02:00",
            "terminal",
        )

        conexion.execute("""
            INSERT INTO desafios_fichaje (
                token,
                empleado_id,
                tipo,
                modalidad,
                fecha_creacion,
                fecha_expiracion,
                origen
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, datos)

        conexion.commit()

        try:
            conexion.execute("""
                INSERT INTO desafios_fichaje (
                    token,
                    empleado_id,
                    tipo,
                    modalidad,
                    fecha_creacion,
                    fecha_expiracion,
                    origen
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, datos)

            conexion.commit()

            duplicado_permitido = True

        except sqlite3.IntegrityError:
            conexion.rollback()
            duplicado_permitido = False

        assert duplicado_permitido is False

    finally:
        conexion.close()
        
    
def test_crea_tabla_autorizaciones_webauthn(
    db_path,
):
    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        conexion.commit()

        tabla = conexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'autorizaciones_webauthn'
        """).fetchone()

        assert tabla is not None

    finally:
        conexion.close()


def test_token_autorizacion_es_unico(
    db_path,
):
    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        datos = (
            1,
            "token-registro-unico",
            "2026-10-13 12:00:00",
            "2026-10-13 12:10:00",
        )

        conexion.execute("""
            INSERT INTO autorizaciones_webauthn (
                empleado_id,
                token,
                fecha_creacion,
                fecha_expiracion
            )
            VALUES (?, ?, ?, ?)
        """, datos)

        conexion.commit()

        try:
            conexion.execute("""
                INSERT INTO autorizaciones_webauthn (
                    empleado_id,
                    token,
                    fecha_creacion,
                    fecha_expiracion
                )
                VALUES (?, ?, ?, ?)
            """, datos)

            conexion.commit()

            duplicado_permitido = True

        except sqlite3.IntegrityError:
            conexion.rollback()
            duplicado_permitido = False

        assert duplicado_permitido is False

    finally:
        conexion.close()


def test_autorizacion_pertenece_a_empleado(
    db_path,
):
    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        conexion.execute("""
            INSERT INTO autorizaciones_webauthn (
                empleado_id,
                token,
                fecha_creacion,
                fecha_expiracion
            )
            VALUES (?, ?, ?, ?)
        """, (
            1,
            "token-empleado-test",
            "2026-10-13 12:00:00",
            "2026-10-13 12:10:00",
        ))

        conexion.commit()

        autorizacion = conexion.execute("""
            SELECT
                empleado_id,
                usado
            FROM autorizaciones_webauthn
            WHERE token = ?
        """, (
            "token-empleado-test",
        )).fetchone()

        assert autorizacion is not None
        assert autorizacion[0] == 1
        assert autorizacion[1] == 0

    finally:
        conexion.close()
     
     
def iniciar_sesion_admin(
    client,
):
    with client.session_transaction() as sesion:
        sesion["admin_id"] = 1


def test_admin_puede_crear_autorizacion_passkey(
    client,
    db_path,
):
    iniciar_sesion_admin(
        client
    )

    respuesta = client.post(
        "/admin/empleados/1/passkey/autorizar"
    )

    assert respuesta.status_code == 200

    conexion = sqlite3.connect(
        db_path
    )

    try:
        autorizacion = conexion.execute("""
            SELECT
                empleado_id,
                token,
                usado
            FROM autorizaciones_webauthn
            WHERE empleado_id = 1
        """).fetchone()

        assert autorizacion is not None
        assert autorizacion[0] == 1
        assert autorizacion[1]
        assert autorizacion[2] == 0

    finally:
        conexion.close()


def test_no_admin_no_puede_crear_autorizacion_passkey(
    client,
    db_path,
):
    respuesta = client.post(
        "/admin/empleados/1/passkey/autorizar"
    )

    assert respuesta.status_code == 302
    assert (
        "/admin/login"
        in respuesta.headers["Location"]
    )

    conexion = sqlite3.connect(
        db_path
    )

    try:
        total = conexion.execute("""
            SELECT COUNT(*)
            FROM autorizaciones_webauthn
        """).fetchone()[0]

        assert total == 0

    finally:
        conexion.close()


def test_no_se_puede_autorizar_passkey_empleado_inactivo(
    client,
    db_path,
):
    iniciar_sesion_admin(
        client
    )

    conexion = sqlite3.connect(
        db_path
    )

    try:
        conexion.execute("""
            UPDATE empleados
            SET activo = 0
            WHERE id = 1
        """)

        conexion.commit()

    finally:
        conexion.close()

    respuesta = client.post(
        "/admin/empleados/1/passkey/autorizar"
    )

    assert respuesta.status_code == 302

    conexion = sqlite3.connect(
        db_path
    )

    try:
        total = conexion.execute("""
            SELECT COUNT(*)
            FROM autorizaciones_webauthn
            WHERE empleado_id = 1
        """).fetchone()[0]

        assert total == 0

    finally:
        conexion.close()


def test_nueva_autorizacion_invalida_anterior(
    client,
    db_path,
):
    iniciar_sesion_admin(
        client
    )

    client.post(
        "/admin/empleados/1/passkey/autorizar"
    )

    client.post(
        "/admin/empleados/1/passkey/autorizar"
    )

    conexion = sqlite3.connect(
        db_path
    )

    try:
        autorizaciones = conexion.execute("""
            SELECT usado
            FROM autorizaciones_webauthn
            WHERE empleado_id = 1
            ORDER BY id
        """).fetchall()

        assert len(autorizaciones) == 2
        assert autorizaciones[0][0] == 1
        assert autorizaciones[1][0] == 0

    finally:
        conexion.close()   

def test_autorizaciones_tiene_challenge(
    db_path,
):
    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        migrar_autorizaciones_webauthn(
            conexion
        )

        columnas = conexion.execute("""
            PRAGMA table_info(
                autorizaciones_webauthn
            )
        """).fetchall()

        nombres = [
            columna[1]
            for columna in columnas
        ]

        assert "challenge" in nombres

    finally:
        conexion.close()


def test_migracion_autorizaciones_es_idempotente(
    db_path,
):
    conexion = sqlite3.connect(
        db_path
    )

    try:
        crear_tablas_identidad(
            conexion
        )

        migrar_autorizaciones_webauthn(
            conexion
        )

        migrar_autorizaciones_webauthn(
            conexion
        )

        conexion.commit()

        columnas = conexion.execute("""
            PRAGMA table_info(
                autorizaciones_webauthn
            )
        """).fetchall()

        challenges = [
            columna
            for columna in columnas
            if columna[1] == "challenge"
        ]

        assert len(challenges) == 1

    finally:
        conexion.close()
        
def test_opciones_registro_webauthn_sin_token(
    client,
):
    respuesta = client.post(
        "/webauthn/registro/opciones",
        json={},
    )

    assert respuesta.status_code == 400

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_opciones_registro_webauthn_token_inexistente(
    client,
):
    respuesta = client.post(
        "/webauthn/registro/opciones",
        json={
            "token": "token-que-no-existe",
        },
    )

    assert respuesta.status_code == 404

    datos = respuesta.get_json()

    assert datos["ok"] is False


def test_opciones_registro_webauthn_valido(
    client,
    db_path,
):
    from datetime import (
        datetime,
        timedelta,
    )

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado
        )
        VALUES (?, ?, ?, ?, 0)
    """, (
        1,
        "token-webauthn-test",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.post(
        "/webauthn/registro/opciones",
        json={
            "token":
                "token-webauthn-test",
        },
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["ok"] is True

    public_key = datos["publicKey"]

    assert (
        public_key["rp"]["id"]
        == "localhost"
    )

    assert (
        public_key["rp"]["name"]
        == "MAIS Control Horario"
    )

    assert (
        public_key[
            "authenticatorSelection"
        ]["residentKey"]
        == "required"
    )

    assert (
        public_key[
            "authenticatorSelection"
        ]["userVerification"]
        == "required"
    )

    assert public_key["challenge"]

    conexion = sqlite3.connect(
        db_path
    )

    challenge_guardado = (
        conexion.execute("""
            SELECT challenge
            FROM autorizaciones_webauthn
            WHERE token = ?
        """, (
            "token-webauthn-test",
        )).fetchone()[0]
    )

    conexion.close()

    assert challenge_guardado
    assert (
        challenge_guardado
        == public_key["challenge"]
    )


def test_opciones_registro_rechaza_autorizacion_usada(
    client,
    db_path,
):
    from datetime import (
        datetime,
        timedelta,
    )

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado
        )
        VALUES (?, ?, ?, ?, 1)
    """, (
        1,
        "token-usado-test",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.post(
        "/webauthn/registro/opciones",
        json={
            "token": "token-usado-test",
        },
    )

    assert respuesta.status_code == 410
    assert (
        respuesta.get_json()["ok"]
        is False
    )


def test_opciones_registro_rechaza_autorizacion_caducada(
    client,
    db_path,
):
    from datetime import (
        datetime,
        timedelta,
    )

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado
        )
        VALUES (?, ?, ?, ?, 0)
    """, (
        1,
        "token-caducado-test",
        (
            ahora
            - timedelta(minutes=20)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            - timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.post(
        "/webauthn/registro/opciones",
        json={
            "token":
                "token-caducado-test",
        },
    )

    assert respuesta.status_code == 410
    assert (
        respuesta.get_json()["ok"]
        is False
    )        
    
def test_verificar_registro_sin_token(
    client,
):
    respuesta = client.post(
        "/webauthn/registro/verificar",
        json={
            "credential": {},
        },
    )

    assert respuesta.status_code == 400
    assert (
        respuesta.get_json()["ok"]
        is False
    )


def test_verificar_registro_sin_credencial(
    client,
):
    respuesta = client.post(
        "/webauthn/registro/verificar",
        json={
            "token": "token-test",
        },
    )

    assert respuesta.status_code == 400
    assert (
        respuesta.get_json()["ok"]
        is False
    )


def test_verificar_registro_sin_challenge(
    client,
    db_path,
):
    from datetime import (
        datetime,
        timedelta,
    )

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado,
            challenge
        )
        VALUES (?, ?, ?, ?, 0, NULL)
    """, (
        1,
        "token-sin-challenge",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
    ))

    conexion.commit()
    conexion.close()

    respuesta = client.post(
        "/webauthn/registro/verificar",
        json={
            "token":
                "token-sin-challenge",

            "credential": {
                "id": "credencial-test",
            },
        },
    )

    assert respuesta.status_code == 400
    assert (
        respuesta.get_json()["ok"]
        is False
    )


def test_verificar_registro_correcto(
    client,
    db_path,
    monkeypatch,
):
    from datetime import (
        datetime,
        timedelta,
    )

    from types import SimpleNamespace

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado,
            challenge
        )
        VALUES (?, ?, ?, ?, 0, ?)
    """, (
        1,
        "token-verificacion-correcta",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Y2hhbGxlbmdlLXRlc3Q",
    ))

    conexion.commit()
    conexion.close()

    verificacion_falsa = SimpleNamespace(
        credential_id=(
            b"credential-id-test"
        ),
        credential_public_key=(
            b"public-key-test"
        ),
        sign_count=0,
        user_verified=True,
    )

    monkeypatch.setattr(
        "backend.routes.webauthn."
        "verify_registration_response",
        lambda **kwargs:
            verificacion_falsa,
    )

    respuesta = client.post(
        "/webauthn/registro/verificar",
        json={
            "token":
                "token-verificacion-correcta",

            "credential": {
                "id": "credencial-test",
                "rawId": "credencial-test",
                "type": "public-key",
                "response": {},
            },
        },
    )

    assert respuesta.status_code == 200

    datos = respuesta.get_json()

    assert datos["ok"] is True

    conexion = sqlite3.connect(
        db_path
    )

    credencial = conexion.execute("""
        SELECT
            empleado_id,
            credential_id,
            public_key,
            sign_count,
            activo
        FROM credenciales_webauthn
        WHERE empleado_id = ?
    """, (
        1,
    )).fetchone()

    autorizacion = conexion.execute("""
        SELECT
            usado,
            fecha_uso,
            challenge
        FROM autorizaciones_webauthn
        WHERE token = ?
    """, (
        "token-verificacion-correcta",
    )).fetchone()

    conexion.close()

    assert credencial is not None
    assert credencial[0] == 1
    assert credencial[1]
    assert credencial[2]
    assert credencial[3] == 0
    assert credencial[4] == 1

    assert autorizacion[0] == 1
    assert autorizacion[1] is not None
    assert autorizacion[2] is None


def test_verificar_registro_fallido_no_consume_token(
    client,
    db_path,
    monkeypatch,
):
    from datetime import (
        datetime,
        timedelta,
    )

    conexion = sqlite3.connect(
        db_path
    )

    ahora = datetime.now()

    conexion.execute("""
        INSERT INTO autorizaciones_webauthn (
            empleado_id,
            token,
            fecha_creacion,
            fecha_expiracion,
            usado,
            challenge
        )
        VALUES (?, ?, ?, ?, 0, ?)
    """, (
        1,
        "token-verificacion-fallida",
        ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        (
            ahora
            + timedelta(minutes=10)
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Y2hhbGxlbmdlLXRlc3Q",
    ))

    conexion.commit()
    conexion.close()

    def fallar_verificacion(
        **kwargs,
    ):
        raise ValueError(
            "Credencial inválida"
        )

    monkeypatch.setattr(
        "backend.routes.webauthn."
        "verify_registration_response",
        fallar_verificacion,
    )

    respuesta = client.post(
        "/webauthn/registro/verificar",
        json={
            "token":
                "token-verificacion-fallida",

            "credential": {
                "id": "credencial-invalida",
            },
        },
    )

    assert respuesta.status_code == 400
    assert (
        respuesta.get_json()["ok"]
        is False
    )

    conexion = sqlite3.connect(
        db_path
    )

    autorizacion = conexion.execute("""
        SELECT
            usado,
            fecha_uso
        FROM autorizaciones_webauthn
        WHERE token = ?
    """, (
        "token-verificacion-fallida",
    )).fetchone()

    total_credenciales = (
        conexion.execute("""
            SELECT COUNT(*)
            FROM credenciales_webauthn
        """).fetchone()[0]
    )

    conexion.close()

    assert autorizacion[0] == 0
    assert autorizacion[1] is None
    assert total_credenciales == 0