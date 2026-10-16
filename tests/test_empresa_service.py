import sqlite3

from backend.services.empresa_service import (
    EMPRESA_INICIAL_NOMBRE,
    migrar_multiempresa,
)


def preparar_base_datos(conexion):
    conexion.execute("""
        CREATE TABLE empleados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1
        )
    """)

    conexion.execute("""
        CREATE TABLE administradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)


def test_migracion_crea_empresa_inicial():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        empresa_id = migrar_multiempresa(
            conexion
        )

        empresa = conexion.execute("""
            SELECT id, nombre, activo
            FROM empresas
            WHERE id = ?
        """, (
            empresa_id,
        )).fetchone()

        assert empresa is not None
        assert empresa[1] == EMPRESA_INICIAL_NOMBRE
        assert empresa[2] == 1

    finally:
        conexion.close()


def test_migracion_asigna_empresa_a_datos_existentes():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        conexion.execute("""
            INSERT INTO empleados (
                nombre,
                activo
            )
            VALUES ('Empleado existente', 1)
        """)

        conexion.execute("""
            INSERT INTO administradores (
                usuario,
                password_hash
            )
            VALUES ('admin', 'hash')
        """)

        empresa_id = migrar_multiempresa(
            conexion
        )

        empleado = conexion.execute("""
            SELECT empresa_id
            FROM empleados
            WHERE nombre = 'Empleado existente'
        """).fetchone()

        administrador = conexion.execute("""
            SELECT empresa_id
            FROM administradores
            WHERE usuario = 'admin'
        """).fetchone()

        assert empleado[0] == empresa_id
        assert administrador[0] == empresa_id

    finally:
        conexion.close()


def test_migracion_es_idempotente():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        primer_id = migrar_multiempresa(
            conexion
        )

        segundo_id = migrar_multiempresa(
            conexion
        )

        numero_empresas = conexion.execute("""
            SELECT COUNT(*)
            FROM empresas
        """).fetchone()[0]

        assert primer_id == segundo_id
        assert numero_empresas == 1

    finally:
        conexion.close()


def test_migracion_no_reasigna_datos_de_otra_empresa():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        empresa_inicial_id = migrar_multiempresa(
            conexion
        )

        cursor = conexion.execute("""
            INSERT INTO empresas (
                nombre,
                nombre_comercial,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Empresa Dos S.L.',
                'Empresa Dos',
                'ES',
                'Europe/Madrid',
                1,
                '2026-10-15T00:00:00+00:00'
            )
        """)

        empresa_dos_id = cursor.lastrowid

        conexion.execute("""
            INSERT INTO empleados (
                nombre,
                activo,
                empresa_id
            )
            VALUES (?, 1, ?)
        """, (
            "Empleado Empresa Dos",
            empresa_dos_id,
        ))

        migrar_multiempresa(
            conexion
        )

        empresa_empleado = conexion.execute("""
            SELECT empresa_id
            FROM empleados
            WHERE nombre = ?
        """, (
            "Empleado Empresa Dos",
        )).fetchone()[0]

        assert empresa_empleado == empresa_dos_id
        assert empresa_empleado != empresa_inicial_id

    finally:
        conexion.close()