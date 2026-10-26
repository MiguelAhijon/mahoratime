from datetime import datetime, timezone

from backend.services.plan_service import asegurar_estructura_planes
from backend.services.registro_service import asegurar_estructura_registros

ESTADOS_VALIDOS = {"prueba", "activa", "impago", "cancelada", "finalizada"}
ESTADOS_ACTIVOS = {"activa", "prueba"}


def asegurar_estructura_suscripciones(conexion):
    asegurar_estructura_planes(conexion)
    asegurar_estructura_registros(conexion)
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS suscripciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            estado TEXT NOT NULL DEFAULT 'activa',
            periodicidad TEXT NOT NULL DEFAULT 'mensual',
            proveedor_pago TEXT,
            referencia_proveedor TEXT,
            fecha_inicio TEXT NOT NULL,
            fecha_fin_periodo TEXT,
            fecha_actualizacion TEXT NOT NULL,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (plan_id) REFERENCES planes(id),
            CHECK (estado IN ('prueba','activa','impago','cancelada','finalizada')),
            CHECK (periodicidad IN ('mensual','anual'))
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_suscripciones_empresa ON suscripciones (empresa_id)")
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_suscripciones_estado ON suscripciones (estado)")


def crear_suscripcion(conexion, empresa_id, plan_id, periodicidad="mensual", proveedor_pago=None, referencia_proveedor=None, estado="activa"):
    asegurar_estructura_suscripciones(conexion)
    periodicidad = (periodicidad or "mensual").strip().lower()
    estado = (estado or "activa").strip().lower()
    if periodicidad not in {"mensual", "anual"}:
        raise ValueError("La periodicidad debe ser mensual o anual.")
    if estado not in ESTADOS_VALIDOS:
        raise ValueError("Estado de suscripción no válido.")
    ahora = datetime.now(timezone.utc).isoformat()
    cursor = conexion.execute("""
        INSERT INTO suscripciones (
            empresa_id, plan_id, estado, periodicidad,
            proveedor_pago, referencia_proveedor,
            fecha_inicio, fecha_actualizacion
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (empresa_id, plan_id, estado, periodicidad, proveedor_pago, referencia_proveedor, ahora, ahora))
    return cursor.lastrowid


def obtener_suscripcion_actual(conexion, empresa_id):
    """Devuelve la última suscripción de la empresa con los datos de su plan."""
    asegurar_estructura_suscripciones(conexion)
    fila = conexion.execute("""
        SELECT
            s.id, s.empresa_id, s.plan_id, s.estado, s.periodicidad,
            s.proveedor_pago, s.referencia_proveedor, s.fecha_inicio,
            s.fecha_fin_periodo, s.fecha_actualizacion,
            p.nombre, p.codigo, p.descripcion,
            p.precio_mensual_centimos, p.precio_anual_centimos,
            p.limite_empleados, p.activo
        FROM suscripciones s
        JOIN planes p ON p.id = s.plan_id
        WHERE s.empresa_id = ?
        ORDER BY s.id DESC
        LIMIT 1
    """, (empresa_id,)).fetchone()
    if fila is None:
        return None
    claves = [
        "id", "empresa_id", "plan_id", "estado", "periodicidad",
        "proveedor_pago", "referencia_proveedor", "fecha_inicio",
        "fecha_fin_periodo", "fecha_actualizacion", "plan_nombre",
        "plan_codigo", "plan_descripcion", "precio_mensual_centimos",
        "precio_anual_centimos", "limite_empleados", "plan_activo",
    ]
    return dict(zip(claves, fila))


def obtener_estado_empresa(conexion, empresa_id):
    """Resumen comercial usado por la aplicación para autorizar y mostrar límites."""
    suscripcion = obtener_suscripcion_actual(conexion, empresa_id)
    total_empleados = conexion.execute(
        "SELECT COUNT(*) FROM empleados WHERE empresa_id = ?",
        (empresa_id,),
    ).fetchone()[0]

    # Compatibilidad temporal con las empresas creadas antes del sistema de suscripciones.
    if suscripcion is None:
        return {
            "suscripcion": None,
            "estado": "legacy",
            "activa": True,
            "plan_nombre": "Plan anterior",
            "limite_empleados": None,
            "empleados_actuales": total_empleados,
            "empleados_disponibles": None,
            "puede_crear_empleado": True,
        }

    limite = suscripcion["limite_empleados"]
    activa = suscripcion["estado"] in ESTADOS_ACTIVOS
    disponibles = None if limite is None else max(0, limite - total_empleados)
    puede_crear = activa and (limite is None or total_empleados < limite)

    return {
        "suscripcion": suscripcion,
        "estado": suscripcion["estado"],
        "activa": activa,
        "plan_nombre": suscripcion["plan_nombre"],
        "limite_empleados": limite,
        "empleados_actuales": total_empleados,
        "empleados_disponibles": disponibles,
        "puede_crear_empleado": puede_crear,
    }


def empresa_tiene_suscripcion_activa(conexion, empresa_id):
    return obtener_estado_empresa(conexion, empresa_id)["activa"]


def comprobar_alta_empleado(conexion, empresa_id):
    estado = obtener_estado_empresa(conexion, empresa_id)
    if not estado["activa"]:
        raise ValueError(
            "La suscripción de esta empresa no está activa. No se pueden crear empleados."
        )
    if not estado["puede_crear_empleado"]:
        limite = estado["limite_empleados"]
        raise ValueError(
            f"Has alcanzado el límite de {limite} empleados de tu plan {estado['plan_nombre']}."
        )
    return estado


def cambiar_estado_suscripcion(conexion, suscripcion_id, nuevo_estado):
    asegurar_estructura_suscripciones(conexion)
    nuevo_estado = (nuevo_estado or "").strip().lower()
    if nuevo_estado not in ESTADOS_VALIDOS:
        raise ValueError("Estado de suscripción no válido.")
    existe = conexion.execute(
        "SELECT id FROM suscripciones WHERE id = ? LIMIT 1",
        (suscripcion_id,),
    ).fetchone()
    if existe is None:
        raise ValueError("La suscripción no existe.")
    ahora = datetime.now(timezone.utc).isoformat()
    conexion.execute(
        "UPDATE suscripciones SET estado = ?, fecha_actualizacion = ? WHERE id = ?",
        (nuevo_estado, ahora, suscripcion_id),
    )


def obtener_suscripciones_plataforma(conexion):
    asegurar_estructura_suscripciones(conexion)
    return conexion.execute("""
        SELECT
            s.id, s.empresa_id, e.nombre_comercial, e.nombre,
            s.estado, s.periodicidad, p.nombre, p.codigo,
            p.limite_empleados, s.fecha_inicio, s.fecha_actualizacion,
            (SELECT COUNT(*) FROM empleados emp WHERE emp.empresa_id = e.id) AS total_empleados
        FROM suscripciones s
        JOIN empresas e ON e.id = s.empresa_id
        JOIN planes p ON p.id = s.plan_id
        WHERE s.id = (
            SELECT MAX(s2.id) FROM suscripciones s2 WHERE s2.empresa_id = s.empresa_id
        )
        ORDER BY s.id DESC
    """).fetchall()


def obtener_resumen_suscripciones(conexion):
    asegurar_estructura_suscripciones(conexion)
    filas = conexion.execute("""
        SELECT estado, COUNT(*)
        FROM suscripciones
        WHERE id IN (SELECT MAX(id) FROM suscripciones GROUP BY empresa_id)
        GROUP BY estado
    """).fetchall()
    conteos = {estado: total for estado, total in filas}
    return {
        "total": sum(conteos.values()),
        "activas": conteos.get("activa", 0),
        "prueba": conteos.get("prueba", 0),
        "impago": conteos.get("impago", 0),
        "canceladas": conteos.get("cancelada", 0),
        "finalizadas": conteos.get("finalizada", 0),
    }


def obtener_solicitudes_suscripcion(conexion):
    asegurar_estructura_suscripciones(conexion)
    return conexion.execute("""
        SELECT r.id,r.nombre_comercial,r.razon_social,r.nombre_responsable,r.apellidos_responsable,
               r.email,r.telefono,r.empleados_estimados,r.estado,r.fecha_alta,
               p.id,p.nombre,p.codigo,p.precio_mensual_centimos,p.precio_anual_centimos
        FROM registros_empresa r JOIN planes p ON p.id=r.plan_id
        ORDER BY CASE r.estado WHEN 'pendiente' THEN 1 WHEN 'en_checkout' THEN 2 WHEN 'confirmado' THEN 3 WHEN 'cancelado' THEN 4 ELSE 5 END,
                 r.fecha_alta DESC,r.id DESC
    """).fetchall()


def obtener_solicitud_suscripcion(conexion, registro_id):
    asegurar_estructura_suscripciones(conexion)
    fila = conexion.execute("""
        SELECT r.id,r.plan_id,r.nombre_responsable,r.apellidos_responsable,r.email,r.telefono,
               r.nombre_comercial,r.razon_social,r.cif,r.pais,r.zona_horaria,r.empleados_estimados,
               r.estado,r.fecha_alta,r.fecha_actualizacion,
               p.nombre,p.codigo,p.descripcion,p.precio_mensual_centimos,p.precio_anual_centimos,p.limite_empleados,
               r.terminal_email,r.admin_email,r.admin_usuario,r.periodicidad,r.empresa_id
        FROM registros_empresa r JOIN planes p ON p.id=r.plan_id
        WHERE r.id=? LIMIT 1
    """, (registro_id,)).fetchone()
    if fila is None:
        return None
    claves = ["id","plan_id","nombre_responsable","apellidos_responsable","email","telefono","nombre_comercial","razon_social","cif","pais","zona_horaria","empleados_estimados","estado","fecha_alta","fecha_actualizacion","plan_nombre","plan_codigo","plan_descripcion","precio_mensual_centimos","precio_anual_centimos","limite_empleados","terminal_email","admin_email","admin_usuario","periodicidad","empresa_id"]
    return dict(zip(claves, fila))
