from datetime import datetime, timedelta
from threading import Thread
from backend.database import conectar_db


def cerrar_vencidas(con, ahora=None):
    """Debe ejecutarse dentro de una transacción BEGIN IMMEDIATE."""
    ahora = ahora or datetime.now()
    con.execute('''CREATE TABLE IF NOT EXISTS configuracion_cierre (
        empresa_id INTEGER PRIMARY KEY, minutos INTEGER NOT NULL CHECK(minutos BETWEEN 0 AND 1440))''')
    filas = con.execute('''SELECT f.id,f.empleado_id,f.fecha_hora,f.modalidad,
        COALESCE(c.minutos,0) FROM fichajes f JOIN empleados e ON e.id=f.empleado_id
        JOIN empresas emp ON emp.id=e.empresa_id
        LEFT JOIN configuracion_cierre c ON c.empresa_id=e.empresa_id
        WHERE emp.activo=1 AND COALESCE(c.minutos,0)>0 AND f.tipo='entrada'
        AND f.id=(SELECT MAX(x.id) FROM fichajes x WHERE x.empleado_id=f.empleado_id)''').fetchall()
    total=0
    for _, empleado, fecha, modalidad, minutos in filas:
        try:
            limite=datetime.strptime(fecha,'%Y-%m-%d %H:%M:%S')+timedelta(minutes=minutos)
        except (ValueError, TypeError):
            continue
        if limite > ahora:
            continue
        con.execute('''INSERT INTO fichajes (empleado_id,tipo,fecha,hora,firma,fecha_hora,modalidad,
            metodo_autenticacion,origen_fichaje,credencial_verificada)
            VALUES (?, 'salida', ?, ?, NULL, ?, ?, 'automatico', 'cierre_automatico', 0)''',
            (empleado,limite.strftime('%d/%m/%Y'),limite.strftime('%H:%M:%S'),limite.strftime('%Y-%m-%d %H:%M:%S'),modalidad))
        total+=1
    return total


def iniciar_cierre_automatico(app):
    from time import sleep
    def ejecutar():
        with app.app_context():
            while True:
                try:
                    with conectar_db() as con:
                        try:
                            con.execute('BEGIN IMMEDIATE')
                            cerrar_vencidas(con)
                        finally:
                            pass
                        con.commit()
                    con.close()
                except Exception:
                    app.logger.exception('Error en cierre automático')
                    try:
                        con.close()
                    except Exception:
                        pass
                sleep(30)
    Thread(target=ejecutar, daemon=True, name='cierre-automatico').start()


def datos_cierre(empresa_id):
    con=conectar_db()
    try:
        con.execute('''CREATE TABLE IF NOT EXISTS configuracion_cierre (empresa_id INTEGER PRIMARY KEY, minutos INTEGER NOT NULL CHECK(minutos BETWEEN 0 AND 1440))''')
        fila=con.execute('SELECT minutos FROM configuracion_cierre WHERE empresa_id=?',(empresa_id,)).fetchone()
        pendientes=con.execute('''SELECT f.id,e.nombre,f.fecha_hora FROM fichajes f JOIN empleados e ON e.id=f.empleado_id WHERE e.empresa_id=? AND f.origen_fichaje='cierre_automatico' ORDER BY f.id DESC''',(empresa_id,)).fetchall()
        con.commit()
        return (fila[0] if fila else 0), pendientes
    finally:
        con.close()
