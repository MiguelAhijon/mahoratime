from datetime import datetime, timezone


EMPRESA_INICIAL_NOMBRE = "Informática MAIS S.L."
EMPRESA_INICIAL_NOMBRE_COMERCIAL = "Informática MAIS"
EMPRESA_INICIAL_PAIS = "ES"
EMPRESA_INICIAL_ZONA_HORARIA = "Europe/Madrid"


def _obtener_columnas(conexion, tabla):
    """
    Devuelve los nombres de las columnas existentes
    en una tabla SQLite.
    """

    filas = conexion.execute(
        f"PRAGMA table_info({tabla})"
    ).fetchall()

    return {
        fila[1]
        for fila in filas
    }


def crear_tabla_empresas(conexion):
    """
    Crea la tabla de empresas de MAHORA.

    Cada cliente de la plataforma tendrá
    su propio registro en esta tabla.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS empresas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            nombre_comercial TEXT,
            cif TEXT,
            pais TEXT NOT NULL DEFAULT 'ES',
            zona_horaria TEXT NOT NULL DEFAULT 'Europe/Madrid',
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL
        )
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_empresas_activo
        ON empresas (activo)
    """)


def obtener_o_crear_empresa_inicial(conexion):
    """
    Obtiene la empresa inicial de la instalación.

    Si todavía no existe, crea Informática MAIS S.L.
    como primer cliente de MAHORA.

    No depende de que su ID sea 1.
    """

    empresa = conexion.execute("""
        SELECT id
        FROM empresas
        WHERE nombre = ?
        LIMIT 1
    """, (
        EMPRESA_INICIAL_NOMBRE,
    )).fetchone()

    if empresa is not None:
        return empresa[0]

    fecha_alta = datetime.now(
        timezone.utc
    ).isoformat()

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
        EMPRESA_INICIAL_NOMBRE,
        EMPRESA_INICIAL_NOMBRE_COMERCIAL,
        EMPRESA_INICIAL_PAIS,
        EMPRESA_INICIAL_ZONA_HORARIA,
        fecha_alta,
    ))

    return cursor.lastrowid


def migrar_empleados_empresa(
    conexion,
    empresa_id,
):
    """
    Añade empresa_id a empleados cuando todavía
    no existe y asigna la empresa inicial a los
    empleados anteriores a la migración.
    """

    columnas = _obtener_columnas(
        conexion,
        "empleados",
    )

    if "empresa_id" not in columnas:
        conexion.execute("""
            ALTER TABLE empleados
            ADD COLUMN empresa_id INTEGER
            REFERENCES empresas(id)
        """)

    conexion.execute("""
        UPDATE empleados
        SET empresa_id = ?
        WHERE empresa_id IS NULL
    """, (
        empresa_id,
    ))

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_empleados_empresa
        ON empleados (empresa_id)
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_empleados_empresa_activo
        ON empleados (
            empresa_id,
            activo
        )
    """)


def migrar_administradores_empresa(
    conexion,
    empresa_id,
):
    """
    Añade empresa_id a los administradores
    existentes y los vincula con la empresa
    inicial.
    """

    columnas = _obtener_columnas(
        conexion,
        "administradores",
    )

    if "empresa_id" not in columnas:
        conexion.execute("""
            ALTER TABLE administradores
            ADD COLUMN empresa_id INTEGER
            REFERENCES empresas(id)
        """)

    conexion.execute("""
        UPDATE administradores
        SET empresa_id = ?
        WHERE empresa_id IS NULL
    """, (
        empresa_id,
    ))

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_administradores_empresa
        ON administradores (empresa_id)
    """)


def migrar_multiempresa(conexion):
    """
    Prepara una instalación existente de MAHORA
    para trabajar con múltiples empresas.

    La migración es idempotente:
    puede ejecutarse varias veces sin duplicar
    la empresa inicial ni volver a crear columnas.

    Devuelve el ID de la empresa inicial.
    """

    crear_tabla_empresas(
        conexion
    )

    empresa_id = (
        obtener_o_crear_empresa_inicial(
            conexion
        )
    )

    migrar_empleados_empresa(
        conexion,
        empresa_id,
    )

    migrar_administradores_empresa(
        conexion,
        empresa_id,
    )

    return empresa_id