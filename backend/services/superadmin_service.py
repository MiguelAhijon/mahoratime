from datetime import datetime, timezone
import sqlite3

from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)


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


def crear_tabla_superadministradores(conexion):
    """
    Crea y actualiza la tabla de superadministradores
    globales de MAHORATIME.

    Los superadministradores administran la plataforma
    completa y no pertenecen a ninguna empresa cliente.

    El campo usuario se conserva por compatibilidad con
    instalaciones anteriores.

    El email será el identificador utilizado por la nueva
    autenticación global de MAHORATIME.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS superadministradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL COLLATE NOCASE UNIQUE,
            email TEXT,
            password_hash TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL,
            ultimo_acceso TEXT
        )
    """)

    columnas = _obtener_columnas(
        conexion,
        "superadministradores",
    )

    if "email" not in columnas:
        conexion.execute("""
            ALTER TABLE superadministradores
            ADD COLUMN email TEXT
        """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_superadministradores_activo
        ON superadministradores (activo)
    """)

    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_superadministradores_email
        ON superadministradores (
            email COLLATE NOCASE
        )
        WHERE email IS NOT NULL
    """)


def asegurar_estructura_superadministracion(
    conexion,
):
    """
    Garantiza que la estructura necesaria para
    la superadministración exista.

    Es una operación idempotente y puede ejecutarse
    sobre instalaciones anteriores sin eliminar datos.
    """

    crear_tabla_superadministradores(
        conexion
    )

    conexion.commit()


def validar_password_superadmin(password):
    """
    Política de contraseña para cuentas con
    acceso global a MAHORATIME.
    """

    if not password:
        return (
            False,
            "La contraseña es obligatoria.",
        )

    if len(password) < 12:
        return (
            False,
            "La contraseña debe tener al menos "
            "12 caracteres.",
        )

    if not any(
        caracter.isupper()
        for caracter in password
    ):
        return (
            False,
            "La contraseña debe contener "
            "al menos una mayúscula.",
        )

    if not any(
        caracter.islower()
        for caracter in password
    ):
        return (
            False,
            "La contraseña debe contener "
            "al menos una minúscula.",
        )

    if not any(
        caracter.isdigit()
        for caracter in password
    ):
        return (
            False,
            "La contraseña debe contener "
            "al menos un número.",
        )

    if not any(
        not caracter.isalnum()
        for caracter in password
    ):
        return (
            False,
            "La contraseña debe contener "
            "al menos un símbolo.",
        )

    return True, None


def crear_superadministrador(
    conexion,
    usuario,
    password,
    email=None,
):
    """
    Crea un superadministrador global.

    La contraseña se almacena exclusivamente
    mediante hash.

    El email puede omitirse para mantener
    compatibilidad durante la transición al
    nuevo sistema de acceso.
    """

    usuario = (
        usuario
        or ""
    ).strip()

    email = (
        email
        or ""
    ).strip().lower()

    if not usuario:
        raise ValueError(
            "El usuario es obligatorio."
        )

    if not email:
        email = None

    valido, mensaje = (
        validar_password_superadmin(
            password
        )
    )

    if not valido:
        raise ValueError(
            mensaje
        )

    asegurar_estructura_superadministracion(
        conexion
    )

    fecha_alta = datetime.now(
        timezone.utc
    ).isoformat()

    password_hash = (
        generate_password_hash(
            password
        )
    )

    try:

        cursor = conexion.execute("""
            INSERT INTO superadministradores (
                usuario,
                email,
                password_hash,
                activo,
                fecha_alta
            )
            VALUES (?, ?, ?, 1, ?)
        """, (
            usuario,
            email,
            password_hash,
            fecha_alta,
        ))

        conexion.commit()

    except sqlite3.IntegrityError as exc:

        conexion.rollback()

        raise ValueError(
            "Ya existe un superadministrador "
            "con ese usuario o email."
        ) from exc

    return cursor.lastrowid


def autenticar_superadministrador(
    conexion,
    identificador,
    password,
):
    """
    Valida las credenciales de un
    superadministrador activo.

    Durante la transición permite localizar la
    cuenta tanto mediante email como mediante el
    usuario antiguo.

    Cuando todos los superadministradores tengan
    email, la interfaz utilizará exclusivamente
    el correo electrónico.
    """

    asegurar_estructura_superadministracion(
        conexion
    )

    identificador = (
        identificador
        or ""
    ).strip()

    if not identificador:
        return None

    superadmin = conexion.execute("""
        SELECT
            id,
            usuario,
            email,
            password_hash,
            activo
        FROM superadministradores
        WHERE (
            email = ? COLLATE NOCASE
            OR usuario = ? COLLATE NOCASE
        )
        AND activo = 1
        LIMIT 1
    """, (
        identificador,
        identificador,
    )).fetchone()

    if superadmin is None:
        return None

    if not check_password_hash(
        superadmin[3],
        password,
    ):
        return None

    return superadmin


def registrar_ultimo_acceso(
    conexion,
    superadmin_id,
):
    """
    Registra el último inicio de sesión
    correcto del superadministrador.
    """

    ahora = datetime.now(
        timezone.utc
    ).isoformat()

    conexion.execute("""
        UPDATE superadministradores
        SET ultimo_acceso = ?
        WHERE id = ?
        AND activo = 1
    """, (
        ahora,
        superadmin_id,
    ))

    conexion.commit()


def obtener_superadministrador_activo(
    conexion,
    superadmin_id,
):
    """
    Comprueba que el superadministrador
    almacenado en sesión sigue existiendo
    y continúa activo.
    """

    asegurar_estructura_superadministracion(
        conexion
    )

    return conexion.execute("""
        SELECT
            id,
            usuario,
            email,
            fecha_alta,
            ultimo_acceso
        FROM superadministradores
        WHERE id = ?
        AND activo = 1
        LIMIT 1
    """, (
        superadmin_id,
    )).fetchone()


def obtener_resumen_plataforma(
    conexion,
):
    """
    Obtiene las principales métricas globales
    de la plataforma.
    """

    total_empresas = conexion.execute("""
        SELECT COUNT(*)
        FROM empresas
    """).fetchone()[0]

    empresas_activas = conexion.execute("""
        SELECT COUNT(*)
        FROM empresas
        WHERE activo = 1
    """).fetchone()[0]

    total_empleados = conexion.execute("""
        SELECT COUNT(*)
        FROM empleados
    """).fetchone()[0]

    total_fichajes = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes
    """).fetchone()[0]

    return {
        "total_empresas": total_empresas,
        "empresas_activas": empresas_activas,
        "empresas_inactivas": (
            total_empresas
            - empresas_activas
        ),
        "total_empleados": total_empleados,
        "total_fichajes": total_fichajes,
    }


def obtener_empresas_plataforma(
    conexion,
):
    """
    Devuelve todas las empresas de MAHORATIME
    junto con información básica de uso.
    """

    return conexion.execute("""
        SELECT
            e.id,
            e.nombre,
            e.nombre_comercial,
            e.slug,
            e.pais,
            e.zona_horaria,
            e.activo,
            e.fecha_alta,
            COUNT(DISTINCT emp.id)
                AS total_empleados,
            COUNT(DISTINCT adm.id)
                AS total_administradores
        FROM empresas e

        LEFT JOIN empleados emp
            ON emp.empresa_id = e.id

        LEFT JOIN administradores adm
            ON adm.empresa_id = e.id

        GROUP BY
            e.id,
            e.nombre,
            e.nombre_comercial,
            e.slug,
            e.pais,
            e.zona_horaria,
            e.activo,
            e.fecha_alta

        ORDER BY
            e.activo DESC,
            COALESCE(
                e.nombre_comercial,
                e.nombre
            ) COLLATE NOCASE
    """).fetchall()


def obtener_detalle_empresa(
    conexion,
    empresa_id,
):
    """
    Obtiene la ficha global de una empresa.

    Todas las métricas se calculan exclusivamente
    para el empresa_id solicitado.
    """

    empresa = conexion.execute("""
        SELECT
            id,
            nombre,
            nombre_comercial,
            slug,
            pais,
            zona_horaria,
            activo,
            fecha_alta
        FROM empresas
        WHERE id = ?
        LIMIT 1
    """, (
        empresa_id,
    )).fetchone()

    if empresa is None:
        return None

    total_empleados = conexion.execute("""
        SELECT COUNT(*)
        FROM empleados
        WHERE empresa_id = ?
    """, (
        empresa_id,
    )).fetchone()[0]

    total_administradores = conexion.execute("""
        SELECT COUNT(*)
        FROM administradores
        WHERE empresa_id = ?
    """, (
        empresa_id,
    )).fetchone()[0]

    total_fichajes = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes f

        INNER JOIN empleados e
            ON e.id = f.empleado_id

        WHERE e.empresa_id = ?
    """, (
        empresa_id,
    )).fetchone()[0]

    total_terminales = conexion.execute("""
        SELECT COUNT(*)
        FROM terminales
        WHERE empresa_id = ?
    """, (
        empresa_id,
    )).fetchone()[0]

    return {
        "id": empresa[0],
        "nombre": empresa[1],
        "nombre_comercial": (
            empresa[2]
            or empresa[1]
        ),
        "slug": empresa[3],
        "pais": empresa[4],
        "zona_horaria": empresa[5],
        "activo": bool(empresa[6]),
        "fecha_alta": empresa[7],
        "total_empleados": total_empleados,
        "total_administradores": (
            total_administradores
        ),
        "total_fichajes": total_fichajes,
        "total_terminales": total_terminales,
    }