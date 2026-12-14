from datetime import datetime


def asegurar_estructura_cuentas_empleado(con):
    con.execute("""CREATE TABLE IF NOT EXISTS cuentas_empleado (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        empleado_id INTEGER NOT NULL UNIQUE,
        empresa_id INTEGER NOT NULL,
        email TEXT NOT NULL COLLATE NOCASE,
        activo INTEGER NOT NULL DEFAULT 1,
        fecha_alta TEXT NOT NULL,
        ultimo_acceso TEXT,
        FOREIGN KEY (empleado_id) REFERENCES empleados(id),
        FOREIGN KEY (empresa_id) REFERENCES empresas(id),
        UNIQUE (empresa_id, email)
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_cuentas_empleado_empresa ON cuentas_empleado(empresa_id)")
    con.execute("""CREATE TABLE IF NOT EXISTS desafios_acceso_empleado (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token TEXT NOT NULL UNIQUE,
        empleado_id INTEGER NOT NULL,
        challenge TEXT NOT NULL,
        fecha_creacion TEXT NOT NULL,
        fecha_expiracion TEXT NOT NULL,
        usado INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (empleado_id) REFERENCES empleados(id)
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_desafios_acceso_empleado ON desafios_acceso_empleado(empleado_id, usado)")


def normalizar_email(email):
    return str(email or "").strip().lower()


def listar_cuentas_por_email(con, email):
    asegurar_estructura_cuentas_empleado(con)
    return con.execute("""SELECT c.id,c.empleado_id,c.empresa_id,c.email,c.activo,
                              e.nombre,e.activo,emp.activo,emp.slug,emp.nombre_comercial,emp.nombre
        FROM cuentas_empleado c
        JOIN empleados e ON e.id=c.empleado_id AND e.empresa_id=c.empresa_id
        JOIN empresas emp ON emp.id=c.empresa_id
        WHERE c.email=? COLLATE NOCASE AND c.activo=1 AND e.activo=1 AND emp.activo=1
        ORDER BY COALESCE(NULLIF(emp.nombre_comercial,''),emp.nombre) COLLATE NOCASE, c.id
    """, (normalizar_email(email),)).fetchall()


def obtener_cuenta_por_email(con, email, empresa_id=None):
    asegurar_estructura_cuentas_empleado(con)
    if empresa_id is None:
        cuentas = listar_cuentas_por_email(con, email)
        return cuentas[0] if len(cuentas) == 1 else None
    return con.execute("""SELECT c.id,c.empleado_id,c.empresa_id,c.email,c.activo,
                              e.nombre,e.activo,emp.activo,emp.slug,emp.nombre_comercial,emp.nombre
        FROM cuentas_empleado c
        JOIN empleados e ON e.id=c.empleado_id AND e.empresa_id=c.empresa_id
        JOIN empresas emp ON emp.id=c.empresa_id
        WHERE c.email=? COLLATE NOCASE AND c.empresa_id=? LIMIT 1
    """, (normalizar_email(email), empresa_id)).fetchone()


def obtener_cuenta_empleado(con, empleado_id, empresa_id):
    asegurar_estructura_cuentas_empleado(con)
    return con.execute("""SELECT id, empleado_id, empresa_id, email, activo, fecha_alta, ultimo_acceso
        FROM cuentas_empleado WHERE empleado_id=? AND empresa_id=? LIMIT 1
    """, (empleado_id, empresa_id)).fetchone()


def guardar_cuenta_empleado(con, empleado_id, empresa_id, email, activo=1):
    asegurar_estructura_cuentas_empleado(con)
    email = normalizar_email(email)
    if not email or "@" not in email:
        raise ValueError("Introduce un correo electrónico válido para el empleado.")
    empleado = con.execute("SELECT id FROM empleados WHERE id=? AND empresa_id=?", (empleado_id, empresa_id)).fetchone()
    if not empleado:
        raise ValueError("El empleado no pertenece a esta empresa.")
    otra = con.execute("""SELECT empleado_id FROM cuentas_empleado
        WHERE empresa_id=? AND email=? COLLATE NOCASE AND empleado_id<>? LIMIT 1
    """, (empresa_id, email, empleado_id)).fetchone()
    if otra:
        raise ValueError("Ese correo ya está asociado a otro empleado de esta empresa.")
    existente = obtener_cuenta_empleado(con, empleado_id, empresa_id)
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if existente:
        con.execute("UPDATE cuentas_empleado SET email=?,activo=? WHERE empleado_id=? AND empresa_id=?",
                    (email, int(bool(activo)), empleado_id, empresa_id))
    else:
        con.execute("""INSERT INTO cuentas_empleado(empleado_id,empresa_id,email,activo,fecha_alta)
            VALUES(?,?,?,?,?)""", (empleado_id, empresa_id, email, int(bool(activo)), ahora))


def marcar_ultimo_acceso(con, empleado_id):
    asegurar_estructura_cuentas_empleado(con)
    con.execute("UPDATE cuentas_empleado SET ultimo_acceso=? WHERE empleado_id=?",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), empleado_id))
