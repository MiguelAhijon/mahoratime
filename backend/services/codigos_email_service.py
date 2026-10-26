import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash, check_password_hash


def _ahora():
    return datetime.now(timezone.utc)


def _token_publico():
    return secrets.token_urlsafe(32)


def _codigo():
    return f"{secrets.randbelow(1_000_000):06d}"


def asegurar_estructura_codigos(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS verificaciones_email (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registro_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            codigo_hash TEXT NOT NULL,
            fecha_creacion TEXT NOT NULL,
            fecha_expiracion TEXT NOT NULL,
            usado INTEGER NOT NULL DEFAULT 0,
            intentos INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (registro_id) REFERENCES registros_empresa(id)
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_verificaciones_registro ON verificaciones_email (registro_id)")

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS recuperaciones_admin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            administrador_id INTEGER NOT NULL,
            empresa_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            codigo_hash TEXT NOT NULL,
            fecha_creacion TEXT NOT NULL,
            fecha_expiracion TEXT NOT NULL,
            verificado INTEGER NOT NULL DEFAULT 0,
            usado INTEGER NOT NULL DEFAULT 0,
            intentos INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (administrador_id) REFERENCES administradores(id),
            FOREIGN KEY (empresa_id) REFERENCES empresas(id)
        )
    """)
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_recuperaciones_admin ON recuperaciones_admin (administrador_id, empresa_id)")


def crear_codigo_verificacion(conexion, registro_id, minutos=10):
    asegurar_estructura_codigos(conexion)
    ahora = _ahora()
    codigo = _codigo()
    token = _token_publico()
    conexion.execute("UPDATE verificaciones_email SET usado=1 WHERE registro_id=? AND usado=0", (registro_id,))
    conexion.execute("""
        INSERT INTO verificaciones_email
        (registro_id, token, codigo_hash, fecha_creacion, fecha_expiracion, usado, intentos)
        VALUES (?, ?, ?, ?, ?, 0, 0)
    """, (registro_id, token, generate_password_hash(codigo), ahora.isoformat(), (ahora + timedelta(minutes=minutos)).isoformat()))
    return token, codigo


def verificar_codigo_registro(conexion, token, codigo):
    asegurar_estructura_codigos(conexion)
    fila = conexion.execute("""
        SELECT id, registro_id, codigo_hash, fecha_expiracion, usado, intentos
        FROM verificaciones_email WHERE token=? LIMIT 1
    """, (token,)).fetchone()
    if fila is None or fila[4]:
        return None
    if fila[5] >= 5:
        raise ValueError("Has agotado los intentos. Solicita un código nuevo.")
    if datetime.fromisoformat(fila[3]) < _ahora():
        raise ValueError("El código ha caducado. Solicita uno nuevo.")
    if not check_password_hash(fila[2], (codigo or "").strip()):
        conexion.execute("UPDATE verificaciones_email SET intentos=intentos+1 WHERE id=?", (fila[0],))
        raise ValueError("El código no es correcto.")
    conexion.execute("UPDATE verificaciones_email SET usado=1 WHERE id=?", (fila[0],))
    return fila[1]


def crear_codigo_recuperacion(conexion, administrador_id, empresa_id, minutos=10):
    asegurar_estructura_codigos(conexion)
    ahora = _ahora()
    codigo = _codigo()
    token = _token_publico()
    conexion.execute("UPDATE recuperaciones_admin SET usado=1 WHERE administrador_id=? AND empresa_id=? AND usado=0", (administrador_id, empresa_id))
    conexion.execute("""
        INSERT INTO recuperaciones_admin
        (administrador_id, empresa_id, token, codigo_hash, fecha_creacion, fecha_expiracion, verificado, usado, intentos)
        VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0)
    """, (administrador_id, empresa_id, token, generate_password_hash(codigo), ahora.isoformat(), (ahora + timedelta(minutes=minutos)).isoformat()))
    return token, codigo


def verificar_codigo_recuperacion(conexion, token, codigo):
    asegurar_estructura_codigos(conexion)
    fila = conexion.execute("""
        SELECT id, administrador_id, empresa_id, codigo_hash, fecha_expiracion, usado, intentos
        FROM recuperaciones_admin WHERE token=? LIMIT 1
    """, (token,)).fetchone()
    if fila is None or fila[5]:
        return None
    if fila[6] >= 5:
        raise ValueError("Has agotado los intentos. Solicita un código nuevo.")
    if datetime.fromisoformat(fila[4]) < _ahora():
        raise ValueError("El código ha caducado. Solicita uno nuevo.")
    if not check_password_hash(fila[3], (codigo or "").strip()):
        conexion.execute("UPDATE recuperaciones_admin SET intentos=intentos+1 WHERE id=?", (fila[0],))
        raise ValueError("El código no es correcto.")
    conexion.execute("UPDATE recuperaciones_admin SET verificado=1 WHERE id=?", (fila[0],))
    return fila[1], fila[2]


def obtener_recuperacion_verificada(conexion, token):
    asegurar_estructura_codigos(conexion)
    fila = conexion.execute("""
        SELECT id, administrador_id, empresa_id, fecha_expiracion, verificado, usado
        FROM recuperaciones_admin WHERE token=? LIMIT 1
    """, (token,)).fetchone()
    if fila is None or not fila[4] or fila[5] or datetime.fromisoformat(fila[3]) < _ahora():
        return None
    return fila
