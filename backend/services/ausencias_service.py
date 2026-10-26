from datetime import date, datetime

ESTADOS = {"pendiente", "aprobada", "rechazada", "cancelada"}
TIPOS = {"vacaciones", "permiso", "baja", "asuntos_propios", "otro"}


def asegurar_estructura_ausencias(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS ausencias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            empleado_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            fecha_inicio TEXT NOT NULL,
            fecha_fin TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente',
            motivo TEXT,
            observaciones TEXT,
            creado_por_admin_id INTEGER,
            fecha_creacion TEXT NOT NULL,
            fecha_actualizacion TEXT NOT NULL,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (empleado_id) REFERENCES empleados(id),
            FOREIGN KEY (creado_por_admin_id) REFERENCES administradores(id),
            CHECK (estado IN ('pendiente','aprobada','rechazada','cancelada'))
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_ausencias_empresa_fechas ON ausencias (empresa_id, fecha_inicio, fecha_fin)")


def crear_ausencia(conexion, empresa_id, empleado_id, tipo, fecha_inicio, fecha_fin, motivo, admin_id):
    asegurar_estructura_ausencias(conexion)
    if tipo not in TIPOS:
        raise ValueError("Tipo de ausencia no válido.")
    try:
        inicio = date.fromisoformat(fecha_inicio)
        fin = date.fromisoformat(fecha_fin)
    except ValueError as exc:
        raise ValueError("Las fechas no son válidas.") from exc
    if fin < inicio:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    empleado = conexion.execute("SELECT 1 FROM empleados WHERE id=? AND empresa_id=?", (empleado_id, empresa_id)).fetchone()
    if not empleado:
        raise ValueError("El empleado no pertenece a tu empresa.")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conexion.execute("""
        INSERT INTO ausencias (empresa_id,empleado_id,tipo,fecha_inicio,fecha_fin,estado,motivo,creado_por_admin_id,fecha_creacion,fecha_actualizacion)
        VALUES (?,?,?,?,?,'pendiente',?,?,?,?)
    """, (empresa_id, empleado_id, tipo, fecha_inicio, fecha_fin, motivo or None, admin_id, ahora, ahora))
    return cur.lastrowid


def cambiar_estado_ausencia(conexion, empresa_id, ausencia_id, estado, observaciones=None):
    asegurar_estructura_ausencias(conexion)
    if estado not in ESTADOS:
        raise ValueError("Estado no válido.")
    existe = conexion.execute("SELECT 1 FROM ausencias WHERE id=? AND empresa_id=?", (ausencia_id, empresa_id)).fetchone()
    if not existe:
        raise ValueError("La ausencia no existe.")
    conexion.execute("""
        UPDATE ausencias SET estado=?, observaciones=?, fecha_actualizacion=? WHERE id=? AND empresa_id=?
    """, (estado, observaciones or None, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ausencia_id, empresa_id))


def obtener_ausencias(conexion, empresa_id):
    asegurar_estructura_ausencias(conexion)
    return conexion.execute("""
        SELECT a.id,e.nombre,a.tipo,a.fecha_inicio,a.fecha_fin,a.estado,a.motivo,a.observaciones,a.fecha_creacion
        FROM ausencias a JOIN empleados e ON e.id=a.empleado_id
        WHERE a.empresa_id=? ORDER BY a.fecha_inicio DESC,a.id DESC
    """, (empresa_id,)).fetchall()
