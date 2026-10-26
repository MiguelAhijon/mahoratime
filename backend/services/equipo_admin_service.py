from werkzeug.security import generate_password_hash
ROLES=('propietario','administrador','rrhh','supervisor','consulta')
def asegurar_estructura(con):
    cols={r[1] for r in con.execute('PRAGMA table_info(administradores)').fetchall()}
    if 'rol' not in cols: con.execute("ALTER TABLE administradores ADD COLUMN rol TEXT NOT NULL DEFAULT 'administrador'")
    if 'activo' not in cols: con.execute("ALTER TABLE administradores ADD COLUMN activo INTEGER NOT NULL DEFAULT 1")
    # El primer admin de cada empresa se considera propietario si todavía no existe uno.
    empresas=con.execute('SELECT DISTINCT empresa_id FROM administradores WHERE empresa_id IS NOT NULL').fetchall()
    for (eid,) in empresas:
        if not con.execute("SELECT 1 FROM administradores WHERE empresa_id=? AND rol='propietario'",(eid,)).fetchone():
            fila=con.execute('SELECT id FROM administradores WHERE empresa_id=? ORDER BY id LIMIT 1',(eid,)).fetchone()
            if fila: con.execute("UPDATE administradores SET rol='propietario' WHERE id=?",(fila[0],))
def listar(con,empresa_id):
    asegurar_estructura(con); return con.execute('SELECT id,usuario,email,rol,activo FROM administradores WHERE empresa_id=? ORDER BY id',(empresa_id,)).fetchall()
def crear(con,empresa_id,usuario,email,password,rol):
    asegurar_estructura(con); usuario=(usuario or '').strip(); email=(email or '').strip().lower(); rol=(rol or 'administrador').strip()
    if rol not in ROLES: raise ValueError('Rol no válido.')
    if len(usuario)<2 or '@' not in email or len(password or '')<10: raise ValueError('Usuario, email o contraseña no válidos. La contraseña debe tener al menos 10 caracteres.')
    if con.execute('SELECT 1 FROM administradores WHERE empresa_id=? AND (lower(usuario)=lower(?) OR lower(email)=lower(?))',(empresa_id,usuario,email)).fetchone(): raise ValueError('Ya existe un administrador con ese usuario o email.')
    cur=con.execute('INSERT INTO administradores(usuario,password_hash,empresa_id,email,rol,activo) VALUES(?,?,?,?,?,1)',(usuario,generate_password_hash(password),empresa_id,email,rol)); return cur.lastrowid
def actualizar(con,empresa_id,admin_id,rol,activo,actor_id):
    asegurar_estructura(con); rol=(rol or '').strip()
    if rol not in ROLES: raise ValueError('Rol no válido.')
    fila=con.execute('SELECT rol FROM administradores WHERE id=? AND empresa_id=?',(admin_id,empresa_id)).fetchone()
    if not fila: raise ValueError('Administrador no válido.')
    if admin_id==actor_id and not activo: raise ValueError('No puedes desactivar tu propia cuenta.')
    if fila[0]=='propietario' and (rol!='propietario' or not activo):
        n=con.execute("SELECT COUNT(*) FROM administradores WHERE empresa_id=? AND rol='propietario' AND activo=1",(empresa_id,)).fetchone()[0]
        if n<=1: raise ValueError('La empresa debe conservar al menos un propietario activo.')
    con.execute('UPDATE administradores SET rol=?,activo=? WHERE id=? AND empresa_id=?',(rol,1 if activo else 0,admin_id,empresa_id))
def rol_actual(con,admin_id,empresa_id):
    asegurar_estructura(con); f=con.execute('SELECT rol,activo FROM administradores WHERE id=? AND empresa_id=?',(admin_id,empresa_id)).fetchone(); return f if f else None
