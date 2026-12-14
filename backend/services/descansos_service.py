from datetime import datetime


def asegurar(con):
    con.execute("CREATE TABLE IF NOT EXISTS configuracion_descansos (empresa_id INTEGER PRIMARY KEY, remunerado INTEGER NOT NULL DEFAULT 0)")
    con.execute("""CREATE TABLE IF NOT EXISTS descansos (
        id INTEGER PRIMARY KEY, empresa_id INTEGER NOT NULL, empleado_id INTEGER NOT NULL,
        entrada_id INTEGER NOT NULL, inicio TEXT NOT NULL, fin TEXT,
        remunerado INTEGER NOT NULL, cierre_sistema INTEGER NOT NULL DEFAULT 0)""")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS descanso_abierto ON descansos(empresa_id,empleado_id) WHERE fin IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS descanso_entrada ON descansos(entrada_id)")
    con.execute("""CREATE TRIGGER IF NOT EXISTS descanso_cerrar_salida AFTER INSERT ON fichajes
        WHEN NEW.tipo='salida' BEGIN
        UPDATE descansos SET fin=MAX(inicio,NEW.fecha_hora), cierre_sistema=1
        WHERE empleado_id=NEW.empleado_id AND fin IS NULL;
        END""")


def registrar(con, empresa, empleado, accion, ahora=None):
    asegurar(con)
    if not con.execute("SELECT 1 FROM empleados e JOIN empresas p ON p.id=e.empresa_id WHERE e.id=? AND e.empresa_id=? AND e.activo=1 AND p.activo=1", (empleado,empresa)).fetchone():
        raise ValueError('Empleado no activo.')
    ultimo=con.execute("SELECT id,tipo,fecha_hora FROM fichajes WHERE empleado_id=? ORDER BY id DESC LIMIT 1",(empleado,)).fetchone()
    if not ultimo or ultimo[1]!='entrada':
        raise ValueError('Debes tener una jornada abierta.')
    fecha=(ahora or datetime.now()).strftime('%Y-%m-%d %H:%M:%S')
    abierto=con.execute('SELECT id,entrada_id,inicio FROM descansos WHERE empresa_id=? AND empleado_id=? AND fin IS NULL',(empresa,empleado)).fetchone()
    if accion=='inicio' and not abierto:
        pago=con.execute('SELECT remunerado FROM configuracion_descansos WHERE empresa_id=?',(empresa,)).fetchone()
        con.execute('INSERT INTO descansos(empresa_id,empleado_id,entrada_id,inicio,remunerado) VALUES(?,?,?,?,?)',(empresa,empleado,ultimo[0],fecha,pago[0] if pago else 0))
    elif accion=='fin' and abierto and abierto[1]==ultimo[0]:
        con.execute('UPDATE descansos SET fin=? WHERE id=?',(max(fecha,abierto[2]),abierto[0]))
    else:
        raise ValueError('La acción no corresponde al estado del descanso.')


def tiempos(con, empresa):
    asegurar(con)
    datos={}
    for entrada,inicio,fin,pago in con.execute('SELECT entrada_id,inicio,fin,remunerado FROM descansos WHERE empresa_id=?',(empresa,)):
        datos.setdefault(entrada,[]).append((inicio,fin,pago))
    return datos
