import hashlib
import hmac
import secrets
import time
from werkzeug.security import generate_password_hash, check_password_hash


def asegurar(con):
    con.execute('CREATE TABLE IF NOT EXISTS pines_empleado (empresa_id INTEGER NOT NULL, empleado_id INTEGER NOT NULL, indice TEXT NOT NULL, hash TEXT NOT NULL, PRIMARY KEY(empresa_id, empleado_id), UNIQUE(empresa_id, indice))')
    con.execute('CREATE TABLE IF NOT EXISTS pin_intentos (empresa_id INTEGER PRIMARY KEY, fallos INTEGER NOT NULL, hasta REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS pin_autorizaciones (token TEXT PRIMARY KEY, empresa_id INTEGER NOT NULL, terminal_id INTEGER NOT NULL, empleado_id INTEGER NOT NULL, indice TEXT NOT NULL, vence REAL NOT NULL)')


def indice(clave, empresa, pin):
    return hmac.new(str(clave).encode(), f'pin:{empresa}:{pin}'.encode(), hashlib.sha256).hexdigest()


def generar(con, clave, empresa, empleado):
    if not con.execute('SELECT 1 FROM empleados WHERE id=? AND empresa_id=? AND activo=1', (empleado, empresa)).fetchone():
        raise ValueError('Empleado no activo.')
    while True:
        pin = f'{secrets.randbelow(1000000):06d}'
        idx = indice(clave, empresa, pin)
        if not con.execute('SELECT 1 FROM pines_empleado WHERE empresa_id=? AND indice=?', (empresa, idx)).fetchone():
            break
    con.execute('INSERT INTO pines_empleado VALUES(?,?,?,?) ON CONFLICT(empresa_id,empleado_id) DO UPDATE SET indice=excluded.indice, hash=excluded.hash', (empresa, empleado, idx, generate_password_hash(pin)))
    con.execute('DELETE FROM pin_autorizaciones WHERE empresa_id=? AND empleado_id=?', (empresa, empleado))
    return pin


def identificar(con, clave, empresa, terminal, pin):
    ahora = time.time()
    fila = con.execute('SELECT fallos,hasta FROM pin_intentos WHERE empresa_id=?', (empresa,)).fetchone()
    fallos = fila[0] if fila and fila[1] > ahora else 0
    if fallos >= 5:
        return None, 'Demasiados intentos. Espera cinco minutos.'
    idx = indice(clave, empresa, pin)
    fila = con.execute('SELECT p.empleado_id,p.hash FROM pines_empleado p JOIN empleados e ON e.id=p.empleado_id AND e.empresa_id=p.empresa_id WHERE p.empresa_id=? AND p.indice=? AND e.activo=1', (empresa, idx)).fetchone()
    if not fila or not check_password_hash(fila[1], pin):
        con.execute('INSERT INTO pin_intentos VALUES(?,?,?) ON CONFLICT(empresa_id) DO UPDATE SET fallos=excluded.fallos,hasta=excluded.hasta', (empresa, fallos+1, ahora+300))
        return None, 'PIN incorrecto.'
    con.execute('DELETE FROM pin_intentos WHERE empresa_id=?', (empresa,))
    con.execute('DELETE FROM pin_autorizaciones WHERE vence<=? OR (empresa_id=? AND terminal_id=?)', (ahora,empresa,terminal))
    token = secrets.token_urlsafe(32)
    con.execute('INSERT INTO pin_autorizaciones VALUES(?,?,?,?,?,?)', (token,empresa,terminal,fila[0],idx,ahora+60))
    return token, None


def autorizado(con, token, empresa, terminal):
    return con.execute('SELECT e.id,e.nombre FROM pin_autorizaciones a JOIN pines_empleado p ON p.empresa_id=a.empresa_id AND p.empleado_id=a.empleado_id AND p.indice=a.indice JOIN empleados e ON e.id=a.empleado_id AND e.empresa_id=a.empresa_id WHERE a.token=? AND a.empresa_id=? AND a.terminal_id=? AND a.vence>? AND e.activo=1', (token,empresa,terminal,time.time())).fetchone()
