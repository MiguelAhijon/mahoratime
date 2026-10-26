def asegurar_estructura_organizacion(con):
    con.executescript('''
    CREATE TABLE IF NOT EXISTS centros_trabajo (
      id INTEGER PRIMARY KEY AUTOINCREMENT, empresa_id INTEGER NOT NULL, nombre TEXT NOT NULL,
      direccion TEXT, activo INTEGER NOT NULL DEFAULT 1,
      UNIQUE(empresa_id,nombre), FOREIGN KEY(empresa_id) REFERENCES empresas(id));
    CREATE TABLE IF NOT EXISTS departamentos (
      id INTEGER PRIMARY KEY AUTOINCREMENT, empresa_id INTEGER NOT NULL, nombre TEXT NOT NULL,
      activo INTEGER NOT NULL DEFAULT 1,
      UNIQUE(empresa_id,nombre), FOREIGN KEY(empresa_id) REFERENCES empresas(id));
    CREATE TABLE IF NOT EXISTS perfiles_empleado (
      empleado_id INTEGER PRIMARY KEY, empresa_id INTEGER NOT NULL, centro_id INTEGER, departamento_id INTEGER,
      puesto TEXT, codigo_empleado TEXT, fecha_alta_laboral TEXT,
      FOREIGN KEY(empleado_id) REFERENCES empleados(id), FOREIGN KEY(empresa_id) REFERENCES empresas(id),
      FOREIGN KEY(centro_id) REFERENCES centros_trabajo(id), FOREIGN KEY(departamento_id) REFERENCES departamentos(id));
    CREATE INDEX IF NOT EXISTS idx_perfiles_empresa ON perfiles_empleado(empresa_id);
    ''')

def obtener_organizacion(con, empresa_id):
    asegurar_estructura_organizacion(con)
    centros=con.execute('SELECT id,nombre,direccion,activo FROM centros_trabajo WHERE empresa_id=? ORDER BY nombre',(empresa_id,)).fetchall()
    departamentos=con.execute('SELECT id,nombre,activo FROM departamentos WHERE empresa_id=? ORDER BY nombre',(empresa_id,)).fetchall()
    empleados=con.execute('''SELECT e.id,e.nombre,e.activo,p.puesto,p.codigo_empleado,p.fecha_alta_laboral,
      c.nombre,d.nombre,p.centro_id,p.departamento_id FROM empleados e LEFT JOIN perfiles_empleado p ON p.empleado_id=e.id
      LEFT JOIN centros_trabajo c ON c.id=p.centro_id LEFT JOIN departamentos d ON d.id=p.departamento_id
      WHERE e.empresa_id=? ORDER BY e.nombre''',(empresa_id,)).fetchall()
    return centros,departamentos,empleados

def crear_centro(con,empresa_id,nombre,direccion=''):
    nombre=(nombre or '').strip()
    if len(nombre)<2: raise ValueError('Indica un nombre válido para el centro.')
    con.execute('INSERT INTO centros_trabajo(empresa_id,nombre,direccion) VALUES(?,?,?)',(empresa_id,nombre,(direccion or '').strip()))

def crear_departamento(con,empresa_id,nombre):
    nombre=(nombre or '').strip()
    if len(nombre)<2: raise ValueError('Indica un nombre válido para el departamento.')
    con.execute('INSERT INTO departamentos(empresa_id,nombre) VALUES(?,?)',(empresa_id,nombre))

def guardar_perfil(con,empresa_id,empleado_id,centro_id,departamento_id,puesto,codigo,fecha_alta):
    asegurar_estructura_organizacion(con)
    if not con.execute('SELECT 1 FROM empleados WHERE id=? AND empresa_id=?',(empleado_id,empresa_id)).fetchone(): raise ValueError('Empleado no válido.')
    def valido(tabla, valor):
        if not valor: return None
        valor=int(valor)
        if not con.execute(f'SELECT 1 FROM {tabla} WHERE id=? AND empresa_id=?',(valor,empresa_id)).fetchone(): raise ValueError('Centro o departamento no válido.')
        return valor
    centro_id=valido('centros_trabajo',centro_id); departamento_id=valido('departamentos',departamento_id)
    con.execute('''INSERT INTO perfiles_empleado(empleado_id,empresa_id,centro_id,departamento_id,puesto,codigo_empleado,fecha_alta_laboral)
      VALUES(?,?,?,?,?,?,?) ON CONFLICT(empleado_id) DO UPDATE SET centro_id=excluded.centro_id,departamento_id=excluded.departamento_id,
      puesto=excluded.puesto,codigo_empleado=excluded.codigo_empleado,fecha_alta_laboral=excluded.fecha_alta_laboral''',
      (empleado_id,empresa_id,centro_id,departamento_id,(puesto or '').strip(),(codigo or '').strip(),fecha_alta or None))
