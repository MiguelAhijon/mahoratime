from datetime import datetime


def asegurar_estructura_auditoria(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER,
            administrador_id INTEGER,
            actor_tipo TEXT NOT NULL DEFAULT 'admin',
            accion TEXT NOT NULL,
            entidad TEXT NOT NULL,
            entidad_id INTEGER,
            detalle TEXT,
            fecha TEXT NOT NULL,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (administrador_id) REFERENCES administradores(id)
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_auditoria_empresa_fecha ON auditoria (empresa_id, fecha)")


def registrar_evento(conexion, empresa_id, administrador_id, accion, entidad, entidad_id=None, detalle=None, actor_tipo="admin"):
    asegurar_estructura_auditoria(conexion)
    conexion.execute("""
        INSERT INTO auditoria (empresa_id, administrador_id, actor_tipo, accion, entidad, entidad_id, detalle, fecha)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (empresa_id, administrador_id, actor_tipo, accion, entidad, entidad_id, detalle, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


def obtener_eventos_empresa(conexion, empresa_id, limite=300):
    asegurar_estructura_auditoria(conexion)
    return conexion.execute("""
        SELECT a.id, a.fecha, a.accion, a.entidad, a.entidad_id, a.detalle,
               COALESCE(ad.usuario, a.actor_tipo) AS actor
        FROM auditoria a
        LEFT JOIN administradores ad ON ad.id = a.administrador_id
        WHERE a.empresa_id = ?
        ORDER BY a.id DESC
        LIMIT ?
    """, (empresa_id, limite)).fetchall()
