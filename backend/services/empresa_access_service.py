from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from backend.services.suscripcion_service import empresa_tiene_suscripcion_activa


def asegurar_estructura_accesos_empresa(conexion):
    """
    Credenciales independientes para abrir el terminal de una empresa.

    No son credenciales de administrador. Su única finalidad es identificar
    la empresa y abrir su terminal compartido.
    """
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS accesos_empresa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL UNIQUE,
            email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_alta TEXT NOT NULL,
            ultimo_acceso TEXT,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id)
        )
    """)
    conexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_accesos_empresa_email
        ON accesos_empresa (email COLLATE NOCASE)
    """)
    conexion.execute("""
        CREATE INDEX IF NOT EXISTS idx_accesos_empresa_empresa
        ON accesos_empresa (empresa_id)
    """)


def crear_o_actualizar_acceso_empresa(conexion, empresa_id, email, password):
    email = (email or "").strip().lower()
    password = password or ""

    if not empresa_id:
        raise ValueError("La empresa es obligatoria.")
    if not email or "@" not in email:
        raise ValueError("Debes indicar un correo electrónico válido.")
    if len(password) < 10:
        raise ValueError("La contraseña debe tener al menos 10 caracteres.")

    asegurar_estructura_accesos_empresa(conexion)

    empresa = conexion.execute("""
        SELECT id
        FROM empresas
        WHERE id = ? AND activo = 1
        LIMIT 1
    """, (empresa_id,)).fetchone()

    if empresa is None:
        raise ValueError("La empresa no existe o está desactivada.")

    password_hash = generate_password_hash(password)
    ahora = datetime.now(timezone.utc).isoformat()

    existente = conexion.execute("""
        SELECT id
        FROM accesos_empresa
        WHERE empresa_id = ?
        LIMIT 1
    """, (empresa_id,)).fetchone()

    if existente:
        conexion.execute("""
            UPDATE accesos_empresa
            SET email = ?, password_hash = ?, activo = 1
            WHERE empresa_id = ?
        """, (email, password_hash, empresa_id))
        return existente[0]

    cursor = conexion.execute("""
        INSERT INTO accesos_empresa (
            empresa_id, email, password_hash, activo, fecha_alta
        ) VALUES (?, ?, ?, 1, ?)
    """, (empresa_id, email, password_hash, ahora))
    return cursor.lastrowid


def autenticar_acceso_empresa(conexion, email, password):
    email = (email or "").strip().lower()

    if not email or not password:
        return None

    asegurar_estructura_accesos_empresa(conexion)

    acceso = conexion.execute("""
        SELECT
            ae.id,
            ae.empresa_id,
            ae.email,
            ae.password_hash,
            ae.activo,
            e.nombre,
            e.nombre_comercial,
            e.slug,
            e.activo
        FROM accesos_empresa ae
        INNER JOIN empresas e ON e.id = ae.empresa_id
        WHERE ae.email = ? COLLATE NOCASE
        LIMIT 1
    """, (email,)).fetchone()

    if acceso is None:
        return None

    if acceso[4] != 1 or acceso[8] != 1:
        return None

    if not empresa_tiene_suscripcion_activa(conexion, acceso[1]):
        return None

    if not check_password_hash(acceso[3], password):
        return None

    conexion.execute("""
        UPDATE accesos_empresa
        SET ultimo_acceso = ?
        WHERE id = ?
    """, (datetime.now(timezone.utc).isoformat(), acceso[0]))

    return acceso
