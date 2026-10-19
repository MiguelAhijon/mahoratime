import secrets
from datetime import datetime, timezone


TERMINAL_INICIAL_NOMBRE = "Terminal principal"


def crear_tabla_terminales(conexion):
    """
    Crea la tabla de terminales físicos o compartidos
    utilizados por las empresas para realizar fichajes.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS terminales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            nombre TEXT NOT NULL,
            token TEXT NOT NULL UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL,
            ultimo_uso TEXT,
            FOREIGN KEY (empresa_id)
                REFERENCES empresas(id)
        )
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_terminales_empresa
        ON terminales (empresa_id)
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_terminales_empresa_activo
        ON terminales (
            empresa_id,
            activo
        )
    """)


def crear_terminal(
    conexion,
    empresa_id,
    nombre,
):
    """
    Registra un nuevo terminal para una empresa.

    El token identifica al terminal y se genera
    exclusivamente en el servidor.
    """

    token = secrets.token_urlsafe(32)

    fecha_alta = (
        datetime.now(timezone.utc)
        .isoformat()
    )

    cursor = conexion.execute("""
        INSERT INTO terminales (
            empresa_id,
            nombre,
            token,
            activo,
            fecha_alta
        )
        VALUES (?, ?, ?, 1, ?)
    """, (
        empresa_id,
        nombre,
        token,
        fecha_alta,
    ))

    return (
        cursor.lastrowid,
        token,
    )


def obtener_terminal_por_token(
    conexion,
    token,
):
    """
    Devuelve un terminal activo identificado
    mediante su token.

    También exige que la empresa propietaria
    del terminal esté activa.
    """

    if not token:
        return None

    return conexion.execute("""
        SELECT
            t.id,
            t.empresa_id,
            t.nombre,
            t.token,
            t.activo
        FROM terminales t
        JOIN empresas e
            ON e.id = t.empresa_id
        WHERE t.token = ?
        AND t.activo = 1
        AND e.activo = 1
        LIMIT 1
    """, (
        token,
    )).fetchone()


def obtener_o_crear_terminal_inicial(
    conexion,
    empresa_id,
):
    """
    Obtiene el terminal inicial de una empresa.

    Si todavía no existe, lo crea.

    La operación es idempotente:
    ejecutar esta función varias veces para
    la misma empresa no crea terminales duplicados.
    """

    terminal = conexion.execute("""
        SELECT
            id,
            token
        FROM terminales
        WHERE empresa_id = ?
        AND nombre = ?
        ORDER BY id
        LIMIT 1
    """, (
        empresa_id,
        TERMINAL_INICIAL_NOMBRE,
    )).fetchone()

    if terminal is not None:
        return (
            terminal[0],
            terminal[1],
        )

    return crear_terminal(
        conexion,
        empresa_id,
        TERMINAL_INICIAL_NOMBRE,
    )

def obtener_terminal_principal_empresa(
    conexion,
    empresa_id,
):
    """
    Devuelve el terminal principal activo de una empresa.

    No crea terminales nuevos.
    También exige que la empresa esté activa.
    """

    if not empresa_id:
        return None

    return conexion.execute("""
        SELECT
            t.id,
            t.empresa_id,
            t.nombre,
            t.token,
            t.activo
        FROM terminales t
        JOIN empresas e
            ON e.id = t.empresa_id
        WHERE t.empresa_id = ?
        AND t.nombre = ?
        AND t.activo = 1
        AND e.activo = 1
        ORDER BY t.id
        LIMIT 1
    """, (
        empresa_id,
        TERMINAL_INICIAL_NOMBRE,
    )).fetchone()