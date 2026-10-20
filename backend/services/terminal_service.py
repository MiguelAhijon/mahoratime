import secrets
from datetime import datetime, timezone

TERMINAL_INICIAL_NOMBRE = "Terminal principal"

def crear_tabla_terminales(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS terminales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            nombre TEXT NOT NULL,
            token TEXT NOT NULL UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL,
            ultimo_uso TEXT,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id)
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_terminales_empresa ON terminales (empresa_id)")
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_terminales_empresa_activo ON terminales (empresa_id, activo)")

def crear_terminal(conexion, empresa_id, nombre):
    token = secrets.token_urlsafe(32)
    fecha_alta = datetime.now(timezone.utc).isoformat()
    cursor = conexion.execute("""
        INSERT INTO terminales (empresa_id, nombre, token, activo, fecha_alta)
        VALUES (?, ?, ?, 1, ?)
    """, (empresa_id, nombre, token, fecha_alta))
    return cursor.lastrowid, token

def obtener_terminal_por_token(conexion, token):
    if not token:
        return None
    return conexion.execute("""
        SELECT t.id, t.empresa_id, t.nombre, t.token, t.activo
        FROM terminales t
        JOIN empresas e ON e.id = t.empresa_id
        WHERE t.token = ? AND t.activo = 1 AND e.activo = 1
        LIMIT 1
    """, (token,)).fetchone()

def obtener_o_crear_terminal_inicial(conexion, empresa_id):
    terminal = conexion.execute("""
        SELECT id, token FROM terminales
        WHERE empresa_id = ? AND nombre = ?
        ORDER BY id LIMIT 1
    """, (empresa_id, TERMINAL_INICIAL_NOMBRE)).fetchone()
    if terminal is not None:
        return terminal[0], terminal[1]
    return crear_terminal(conexion, empresa_id, TERMINAL_INICIAL_NOMBRE)

def obtener_terminal_principal_empresa(conexion, empresa_id):
    if not empresa_id:
        return None
    return conexion.execute("""
        SELECT t.id, t.empresa_id, t.nombre, t.token, t.activo
        FROM terminales t
        JOIN empresas e ON e.id = t.empresa_id
        WHERE t.empresa_id = ? AND t.nombre = ?
          AND t.activo = 1 AND e.activo = 1
        ORDER BY t.id LIMIT 1
    """, (empresa_id, TERMINAL_INICIAL_NOMBRE)).fetchone()

def obtener_terminal_por_id(conexion, terminal_id):
    if not terminal_id:
        return None
    return conexion.execute("""
        SELECT t.id, t.empresa_id, t.nombre, t.token, t.activo
        FROM terminales t
        JOIN empresas e ON e.id = t.empresa_id
        WHERE t.id = ? AND t.activo = 1 AND e.activo = 1
        LIMIT 1
    """, (terminal_id,)).fetchone()
