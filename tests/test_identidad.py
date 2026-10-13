import sqlite3

from backend.services.identidad_service import (
    crear_tablas_identidad,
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