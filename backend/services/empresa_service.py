from datetime import datetime, timezone
import re
import unicodedata


EMPRESA_INICIAL_NOMBRE = "Informática MAIS S.L."
EMPRESA_INICIAL_NOMBRE_COMERCIAL = "Informática MAIS"
EMPRESA_INICIAL_SLUG = "mais"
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


def generar_slug(texto):
    """
    Convierte un nombre en un identificador apto
    para utilizarlo dentro de una URL.

    Ejemplo:
    "Empresa Álvarez S.L." -> "empresa-alvarez-s-l"
    """

    if not texto:
        return ""

    texto = unicodedata.normalize(
        "NFKD",
        texto,
    )

    texto = "".join(
        caracter
        for caracter in texto
        if not unicodedata.combining(caracter)
    )

    texto = texto.lower().strip()

    texto = re.sub(
        r"[^a-z0-9]+",
        "-",
        texto,
    )

    return texto.strip("-")


def crear_tabla_empresas(conexion):
    """
    Crea la tabla de empresas de MAHORA.

    Cada cliente de la plataforma tendrá
    su propio registro en esta tabla.

    El slug identifica públicamente a la empresa
    en las URLs de MAHORA.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS empresas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            nombre_comercial TEXT,
            slug TEXT,
            cif TEXT,
            pais TEXT NOT NULL DEFAULT 'ES',
            zona_horaria TEXT NOT NULL DEFAULT 'Europe/Madrid',
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL
        )
    """)

    columnas = _obtener_columnas(
        conexion,
        "empresas",
    )

    if "slug" not in columnas:
        conexion.execute("""
            ALTER TABLE empresas
            ADD COLUMN slug TEXT
        """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_empresas_activo
        ON empresas (activo)
    """)


def _generar_slug_unico(
    conexion,
    texto,
    empresa_id=None,
):
    """
    Genera un slug que no esté siendo utilizado
    por otra empresa.

    Si ya existe, añade un sufijo numérico:

    empresa
    empresa-2
    empresa-3
    """

    slug_base = generar_slug(texto)

    if not slug_base:
        slug_base = "empresa"

    slug = slug_base
    numero = 2

    while True:
        if empresa_id is None:
            existente = conexion.execute("""
                SELECT id
                FROM empresas
                WHERE slug = ?
                LIMIT 1
            """, (
                slug,
            )).fetchone()
        else:
            existente = conexion.execute("""
                SELECT id
                FROM empresas
                WHERE slug = ?
                  AND id != ?
                LIMIT 1
            """, (
                slug,
                empresa_id,
            )).fetchone()

        if existente is None:
            return slug

        slug = f"{slug_base}-{numero}"
        numero += 1


def migrar_slugs_empresas(conexion):
    """
    Añade un slug a cualquier empresa existente
    que todavía no lo tenga.

    La empresa inicial utiliza el slug estable
    'mais'.

    Para el resto se utiliza primero el nombre
    comercial y, si no existe, el nombre legal.
    """

    empresas = conexion.execute("""
        SELECT
            id,
            nombre,
            nombre_comercial,
            slug
        FROM empresas
        ORDER BY id
    """).fetchall()

    for empresa in empresas:
        empresa_id = empresa[0]
        nombre = empresa[1]
        nombre_comercial = empresa[2]
        slug_actual = empresa[3]

        if (
            slug_actual is not None
            and slug_actual.strip()
        ):
            continue

        if nombre == EMPRESA_INICIAL_NOMBRE:
            slug_deseado = EMPRESA_INICIAL_SLUG
        else:
            slug_deseado = (
                nombre_comercial
                or nombre
            )

        slug = _generar_slug_unico(
            conexion,
            slug_deseado,
            empresa_id=empresa_id,
        )

        conexion.execute("""
            UPDATE empresas
            SET slug = ?
            WHERE id = ?
        """, (
            slug,
            empresa_id,
        ))


def crear_indice_slug_empresas(conexion):
    """
    Crea la restricción de unicidad del slug.

    Se ejecuta después de migrar los registros
    antiguos para evitar conflictos con valores
    NULL procedentes de instalaciones anteriores.
    """

    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_empresas_slug
        ON empresas (slug)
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
            slug,
            pais,
            zona_horaria,
            activo,
            fecha_alta
        )
        VALUES (?, ?, ?, ?, ?, 1, ?)
    """, (
        EMPRESA_INICIAL_NOMBRE,
        EMPRESA_INICIAL_NOMBRE_COMERCIAL,
        EMPRESA_INICIAL_SLUG,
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
    Prepara administradores para una arquitectura multiempresa.

    - Conserva los IDs y contraseñas existentes.
    - Asigna los administradores antiguos a la empresa inicial.
    - Permite repetir el mismo nombre de usuario en empresas distintas.
    - Impide repetir un usuario dentro de la misma empresa.
    - Mantiene el email de administración único globalmente cuando existe.

    Las instalaciones antiguas podían tener `usuario TEXT UNIQUE`, lo que
    impedía que dos empresas diferentes usasen, por ejemplo, `admin`.
    SQLite no permite eliminar esa restricción con ALTER TABLE, por lo que
    la tabla se reconstruye de forma controlada cuando se detecta el esquema
    antiguo.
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

    if "email" not in columnas:
        conexion.execute("""
            ALTER TABLE administradores
            ADD COLUMN email TEXT
        """)

    conexion.execute("""
        UPDATE administradores
        SET empresa_id = ?
        WHERE empresa_id IS NULL
    """, (
        empresa_id,
    ))

    definicion = conexion.execute("""
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'administradores'
    """).fetchone()

    sql_tabla = (definicion[0] or "") if definicion else ""
    esquema_antiguo = "USUARIO TEXT NOT NULL UNIQUE" in sql_tabla.upper() or "USUARIO TEXT UNIQUE NOT NULL" in sql_tabla.upper()

    if esquema_antiguo:
        # PRAGMA foreign_keys no puede cambiarse dentro de una transacción
        # activa. Confirmamos primero las migraciones previas (que son
        # idempotentes) y reconstruimos únicamente esta tabla.
        conexion.commit()
        conexion.execute("PRAGMA foreign_keys = OFF")
        try:
            conexion.execute("DROP TABLE IF EXISTS administradores_nueva")
            conexion.execute("""
                CREATE TABLE administradores_nueva (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    empresa_id INTEGER NOT NULL
                        REFERENCES empresas(id),
                    email TEXT
                )
            """)

            conexion.execute("""
                INSERT INTO administradores_nueva (
                    id, usuario, password_hash, empresa_id, email
                )
                SELECT
                    id, usuario, password_hash, empresa_id, email
                FROM administradores
            """)

            conexion.execute("DROP TABLE administradores")
            conexion.execute("ALTER TABLE administradores_nueva RENAME TO administradores")
        finally:
            conexion.execute("PRAGMA foreign_keys = ON")

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_administradores_empresa
        ON administradores (empresa_id)
    """)

    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_administradores_empresa_usuario
        ON administradores (
            empresa_id,
            usuario COLLATE NOCASE
        )
    """)

    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_administradores_email
        ON administradores (
            email COLLATE NOCASE
        )
        WHERE email IS NOT NULL
    """)

def obtener_empresa_activa_por_id(
    conexion,
    empresa_id,
):
    """
    Obtiene una empresa activa a partir de su ID interno.

    Se utiliza para resolver la empresa vinculada a la
    sesión del administrador sin confiar en datos enviados
    por el navegador.
    """

    if empresa_id is None:
        return None

    return conexion.execute("""
        SELECT
            id,
            nombre,
            nombre_comercial,
            slug,
            pais,
            zona_horaria
        FROM empresas
        WHERE id = ?
          AND activo = 1
        LIMIT 1
    """, (
        empresa_id,
    )).fetchone()


def obtener_empresa_activa_por_slug(
    conexion,
    slug,
):
    """
    Obtiene una empresa activa a partir de su slug público.

    El slug se utiliza en URLs como:

    /e/mais

    Devuelve la fila de la empresa si existe y está activa.
    En caso contrario, devuelve None.
    """

    if not slug:
        return None

    slug = slug.strip().lower()

    return conexion.execute("""
        SELECT
            id,
            nombre,
            nombre_comercial,
            slug,
            pais,
            zona_horaria
        FROM empresas
        WHERE slug = ?
          AND activo = 1
        LIMIT 1
    """, (
        slug,
    )).fetchone()


def migrar_multiempresa(conexion):
    """
    Prepara una instalación existente de MAHORA
    para trabajar con múltiples empresas.

    La migración es idempotente:
    puede ejecutarse varias veces sin duplicar
    empresas, columnas ni slugs.

    También prepara los administradores para
    autenticación mediante email.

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

    migrar_slugs_empresas(
        conexion
    )

    crear_indice_slug_empresas(
        conexion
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