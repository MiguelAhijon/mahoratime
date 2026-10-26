import secrets
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash


def _columnas(conexion):
    return {f[1] for f in conexion.execute("PRAGMA table_info(registros_empresa)").fetchall()}


def crear_tabla_registros_empresa(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS registros_empresa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL,
            nombre_responsable TEXT NOT NULL,
            apellidos_responsable TEXT NOT NULL,
            email TEXT NOT NULL,
            telefono TEXT,
            nombre_comercial TEXT NOT NULL,
            razon_social TEXT NOT NULL,
            cif TEXT,
            pais TEXT NOT NULL DEFAULT 'ES',
            zona_horaria TEXT NOT NULL DEFAULT 'Europe/Madrid',
            empleados_estimados INTEGER,
            estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'en_checkout', 'confirmado', 'cancelado')),
            fecha_alta TEXT NOT NULL,
            fecha_actualizacion TEXT NOT NULL,
            terminal_email TEXT,
            terminal_password_hash TEXT,
            admin_email TEXT,
            admin_usuario TEXT,
            admin_password_hash TEXT,
            periodicidad TEXT NOT NULL DEFAULT 'mensual',
            empresa_id INTEGER,
            email_verificado INTEGER NOT NULL DEFAULT 0,
            fecha_verificacion_email TEXT,
            checkout_token TEXT,
            FOREIGN KEY (plan_id) REFERENCES planes(id),
            FOREIGN KEY (empresa_id) REFERENCES empresas(id)
        )
    """)
    nuevas = {
        "terminal_email": "TEXT",
        "terminal_password_hash": "TEXT",
        "admin_email": "TEXT",
        "admin_usuario": "TEXT",
        "admin_password_hash": "TEXT",
        "periodicidad": "TEXT NOT NULL DEFAULT 'mensual'",
        "empresa_id": "INTEGER REFERENCES empresas(id)",
        "email_verificado": "INTEGER NOT NULL DEFAULT 0",
        "fecha_verificacion_email": "TEXT",
        "checkout_token": "TEXT",
    }
    cols = _columnas(conexion)
    for nombre, tipo in nuevas.items():
        if nombre not in cols:
            conexion.execute(f"ALTER TABLE registros_empresa ADD COLUMN {nombre} {tipo}")
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_registros_empresa_estado ON registros_empresa (estado)")
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_registros_empresa_email ON registros_empresa (email)")
    conexion.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_registros_checkout_token ON registros_empresa (checkout_token) WHERE checkout_token IS NOT NULL")


def asegurar_estructura_registros(conexion):
    crear_tabla_registros_empresa(conexion)


def _validar_disponibilidad(conexion, admin_email, cif):
    if conexion.execute("SELECT 1 FROM administradores WHERE email=? COLLATE NOCASE LIMIT 1", (admin_email,)).fetchone():
        raise ValueError("Ese correo de administración ya está asociado a una empresa.")
    if conexion.execute("SELECT 1 FROM accesos_empresa WHERE email=? COLLATE NOCASE LIMIT 1", (admin_email,)).fetchone():
        raise ValueError("Ese correo ya está asociado al acceso de una empresa.")
    if conexion.execute("SELECT 1 FROM registros_empresa WHERE admin_email=? COLLATE NOCASE AND estado NOT IN ('cancelado') LIMIT 1", (admin_email,)).fetchone():
        raise ValueError("Ya existe una contratación iniciada con ese correo.")
    if cif:
        if conexion.execute("SELECT 1 FROM empresas WHERE cif=? COLLATE NOCASE LIMIT 1", (cif,)).fetchone():
            raise ValueError("Ya existe una empresa registrada con ese NIF/CIF.")
        if conexion.execute("SELECT 1 FROM registros_empresa WHERE cif=? COLLATE NOCASE AND estado NOT IN ('cancelado') LIMIT 1", (cif,)).fetchone():
            raise ValueError("Ya existe una contratación iniciada con ese NIF/CIF.")


def crear_registro_empresa(conexion, plan_id, nombre_responsable, apellidos_responsable, email, telefono,
                           nombre_comercial, razon_social, cif, pais, zona_horaria, empleados_estimados,
                           admin_email=None, admin_usuario=None, admin_password=None, periodicidad="mensual"):
    valores = {
        "nombre_responsable": (nombre_responsable or "").strip(),
        "apellidos_responsable": (apellidos_responsable or "").strip(),
        "email": (email or "").strip().lower(),
        "telefono": (telefono or "").strip() or None,
        "nombre_comercial": (nombre_comercial or "").strip(),
        "razon_social": (razon_social or "").strip(),
        "cif": (cif or "").strip().upper() or None,
        "pais": (pais or "ES").strip().upper(),
        "zona_horaria": (zona_horaria or "Europe/Madrid").strip(),
        "admin_email": (admin_email or "").strip().lower(),
        "admin_usuario": (admin_usuario or "").strip(),
        "periodicidad": (periodicidad or "mensual").strip().lower(),
    }
    if not valores["nombre_responsable"] or not valores["apellidos_responsable"]:
        raise ValueError("Nombre y apellidos del responsable son obligatorios.")
    if "@" not in valores["email"]:
        raise ValueError("Introduce un correo electrónico de contacto válido.")
    if not valores["nombre_comercial"] or not valores["razon_social"]:
        raise ValueError("Nombre comercial y razón social son obligatorios.")
    if empleados_estimados is not None and empleados_estimados <= 0:
        raise ValueError("El número de empleados debe ser mayor que cero.")
    if "@" not in valores["admin_email"]:
        raise ValueError("Introduce un correo válido para administración.")
    if not valores["admin_usuario"]:
        raise ValueError("El usuario administrador es obligatorio.")
    if len(admin_password or "") < 10:
        raise ValueError("La contraseña de administración debe tener al menos 10 caracteres.")
    if valores["periodicidad"] not in {"mensual", "anual"}:
        raise ValueError("Periodicidad no válida.")

    asegurar_estructura_registros(conexion)
    plan = conexion.execute(
        "SELECT id FROM planes WHERE id=? AND activo=1 AND visible_publicamente=1",
        (plan_id,),
    ).fetchone()
    if plan is None:
        raise ValueError("El plan seleccionado ya no está disponible.")
    _validar_disponibilidad(conexion, valores["admin_email"], valores["cif"])

    password_hash_admin = generate_password_hash(admin_password)
    password_hash_terminal = generate_password_hash(admin_password)
    ahora = datetime.now(timezone.utc).isoformat()
    checkout_token = secrets.token_urlsafe(32)
    cursor = conexion.execute("""
        INSERT INTO registros_empresa (
            plan_id,nombre_responsable,apellidos_responsable,email,telefono,
            nombre_comercial,razon_social,cif,pais,zona_horaria,empleados_estimados,
            estado,fecha_alta,fecha_actualizacion,terminal_email,terminal_password_hash,
            admin_email,admin_usuario,admin_password_hash,periodicidad,email_verificado,checkout_token
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,'pendiente',?,?,?,?,?,?,?,?,0,?)
    """, (
        plan_id, valores["nombre_responsable"], valores["apellidos_responsable"], valores["email"], valores["telefono"],
        valores["nombre_comercial"], valores["razon_social"], valores["cif"], valores["pais"], valores["zona_horaria"],
        empleados_estimados, ahora, ahora, valores["admin_email"], password_hash_terminal,
        valores["admin_email"], valores["admin_usuario"], password_hash_admin, valores["periodicidad"], checkout_token,
    ))
    return cursor.lastrowid


def marcar_email_verificado(conexion, registro_id):
    ahora = datetime.now(timezone.utc).isoformat()
    conexion.execute("""
        UPDATE registros_empresa
        SET email_verificado=1, fecha_verificacion_email=?, estado='en_checkout', fecha_actualizacion=?
        WHERE id=? AND empresa_id IS NULL
    """, (ahora, ahora, registro_id))


def marcar_en_checkout(conexion, registro_id):
    ahora = datetime.now(timezone.utc).isoformat()
    conexion.execute("UPDATE registros_empresa SET estado='en_checkout', fecha_actualizacion=? WHERE id=? AND email_verificado=1 AND empresa_id IS NULL", (ahora, registro_id))


def obtener_registro_por_id(conexion, registro_id):
    asegurar_estructura_registros(conexion)
    return conexion.execute("SELECT * FROM registros_empresa WHERE id=? LIMIT 1", (registro_id,)).fetchone()


def obtener_registro_por_checkout_token(conexion, token):
    asegurar_estructura_registros(conexion)
    return conexion.execute("""
        SELECT r.id,r.plan_id,r.nombre_responsable,r.apellidos_responsable,r.email,r.telefono,
               r.nombre_comercial,r.razon_social,r.cif,r.empleados_estimados,r.estado,r.admin_email,
               r.admin_usuario,r.periodicidad,r.empresa_id,r.email_verificado,r.checkout_token,
               p.nombre,p.codigo,p.descripcion,p.precio_mensual_centimos,p.precio_anual_centimos,p.limite_empleados
        FROM registros_empresa r JOIN planes p ON p.id=r.plan_id
        WHERE r.checkout_token=? LIMIT 1
    """, (token,)).fetchone()
