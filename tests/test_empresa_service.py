import sqlite3

from backend.services.empresa_service import (
    EMPRESA_INICIAL_NOMBRE,
    EMPRESA_INICIAL_SLUG,
    generar_slug,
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
            SELECT
                id,
                nombre,
                slug,
                activo
            FROM empresas
            WHERE id = ?
        """, (
            empresa_id,
        )).fetchone()

        assert empresa is not None
        assert empresa[1] == EMPRESA_INICIAL_NOMBRE
        assert empresa[2] == EMPRESA_INICIAL_SLUG
        assert empresa[3] == 1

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

        numero_slugs = conexion.execute("""
            SELECT COUNT(*)
            FROM empresas
            WHERE slug = ?
        """, (
            EMPRESA_INICIAL_SLUG,
        )).fetchone()[0]

        assert primer_id == segundo_id
        assert numero_empresas == 1
        assert numero_slugs == 1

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
                slug,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Empresa Dos S.L.',
                'Empresa Dos',
                'empresa-dos',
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


def test_generar_slug_normaliza_texto():
    assert (
        generar_slug("Empresa Álvarez S.L.")
        == "empresa-alvarez-s-l"
    )

    assert (
        generar_slug("  Mi Empresa  ")
        == "mi-empresa"
    )

    assert (
        generar_slug("Compañía & Servicios")
        == "compania-servicios"
    )


def test_migracion_asigna_slug_a_empresa_antigua():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        migrar_multiempresa(
            conexion
        )

        conexion.execute("""
            INSERT INTO empresas (
                nombre,
                nombre_comercial,
                slug,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Tecnología Álvarez S.L.',
                'Tecnología Álvarez',
                NULL,
                'ES',
                'Europe/Madrid',
                1,
                '2026-10-16T00:00:00+00:00'
            )
        """)

        migrar_multiempresa(
            conexion
        )

        empresa = conexion.execute("""
            SELECT slug
            FROM empresas
            WHERE nombre = ?
        """, (
            "Tecnología Álvarez S.L.",
        )).fetchone()

        assert empresa is not None
        assert empresa[0] == "tecnologia-alvarez"

    finally:
        conexion.close()


def test_migracion_genera_slugs_unicos():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        migrar_multiempresa(
            conexion
        )

        conexion.execute("""
            INSERT INTO empresas (
                nombre,
                nombre_comercial,
                slug,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Primera Empresa Ejemplo S.L.',
                'Empresa Ejemplo',
                NULL,
                'ES',
                'Europe/Madrid',
                1,
                '2026-10-16T00:00:00+00:00'
            )
        """)

        conexion.execute("""
            INSERT INTO empresas (
                nombre,
                nombre_comercial,
                slug,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Segunda Empresa Ejemplo S.L.',
                'Empresa Ejemplo',
                NULL,
                'ES',
                'Europe/Madrid',
                1,
                '2026-10-16T00:00:00+00:00'
            )
        """)

        migrar_multiempresa(
            conexion
        )

        empresas = conexion.execute("""
            SELECT slug
            FROM empresas
            WHERE nombre_comercial = 'Empresa Ejemplo'
            ORDER BY id
        """).fetchall()

        assert len(empresas) == 2
        assert empresas[0][0] == "empresa-ejemplo"
        assert empresas[1][0] == "empresa-ejemplo-2"

    finally:
        conexion.close()


def test_slug_tiene_restriccion_de_unicidad():
    conexion = sqlite3.connect(":memory:")

    try:
        preparar_base_datos(conexion)

        migrar_multiempresa(
            conexion
        )

        conexion.execute("""
            INSERT INTO empresas (
                nombre,
                nombre_comercial,
                slug,
                pais,
                zona_horaria,
                activo,
                fecha_alta
            )
            VALUES (
                'Empresa Uno S.L.',
                'Empresa Uno',
                'slug-repetido',
                'ES',
                'Europe/Madrid',
                1,
                '2026-10-16T00:00:00+00:00'
            )
        """)

        try:
            conexion.execute("""
                INSERT INTO empresas (
                    nombre,
                    nombre_comercial,
                    slug,
                    pais,
                    zona_horaria,
                    activo,
                    fecha_alta
                )
                VALUES (
                    'Empresa Dos S.L.',
                    'Empresa Dos',
                    'slug-repetido',
                    'ES',
                    'Europe/Madrid',
                    1,
                    '2026-10-16T00:00:00+00:00'
                )
            """)

            assert False, (
                "La base de datos ha permitido "
                "dos empresas con el mismo slug."
            )

        except sqlite3.IntegrityError:
            pass

    finally:
        conexion.close()