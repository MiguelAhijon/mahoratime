from datetime import date,datetime,timedelta
from backend.services.horarios_service import asegurar_estructura_horarios,minutos_horario
from backend.services.jornadas_service import calcular_jornadas

def _iso_fecha(valor):
    try: return datetime.strptime(valor,'%d/%m/%Y').strftime('%Y-%m-%d')
    except Exception: return valor

def obtener_cumplimiento(con,empresa_id,desde,hasta):
    asegurar_estructura_horarios(con)
    hoy=date.today(); inicio=datetime.strptime(desde,'%Y-%m-%d').date() if desde else hoy-timedelta(days=30); fin=datetime.strptime(hasta,'%Y-%m-%d').date() if hasta else hoy
    if fin<inicio or (fin-inicio).days>366: raise ValueError('El periodo debe ser válido y de máximo 366 días.')
    empleados=con.execute('SELECT id,nombre FROM empleados WHERE empresa_id=? AND activo=1 ORDER BY nombre',(empresa_id,)).fetchall()
    horarios=con.execute('SELECT empleado_id,dia_semana,activo,hora_inicio,hora_fin,descanso_minutos,hora_inicio_2,hora_fin_2 FROM horarios_empleado WHERE empresa_id=?',(empresa_id,)).fetchall()
    hm={(r[0],r[1]):r for r in horarios}
    fichajes=con.execute('''SELECT f.id,e.id,e.nombre,f.tipo,f.fecha,f.hora,f.fecha_hora,f.modalidad FROM fichajes f JOIN empleados e ON e.id=f.empleado_id WHERE e.empresa_id=? AND f.fecha_hora IS NOT NULL AND date(f.fecha_hora) BETWEEN ? AND ? ORDER BY f.fecha_hora''',(empresa_id,inicio.isoformat(),fin.isoformat())).fetchall()
    from backend.services.descansos_service import tiempos
    jornadas=calcular_jornadas(fichajes, tiempos(con, empresa_id)); reales={}
    for j in jornadas: reales[(j['empleado_id'],j['fecha_iso'])]=reales.get((j['empleado_id'],j['fecha_iso']),0)+j['segundos_totales']//60
    aus=con.execute("SELECT empleado_id,fecha_inicio,fecha_fin FROM ausencias WHERE empresa_id=? AND estado='aprobada' AND fecha_inicio<=? AND fecha_fin>=?",(empresa_id,fin.isoformat(),inicio.isoformat())).fetchall() if con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ausencias'").fetchone() else []
    ausencia=set()
    for eid,a,b in aus:
        d=max(inicio,datetime.strptime(a,'%Y-%m-%d').date()); z=min(fin,datetime.strptime(b,'%Y-%m-%d').date())
        while d<=z: ausencia.add((eid,d.isoformat())); d+=timedelta(days=1)
    resultados=[]
    for eid,nombre in empleados:
        previstos=real=0; dias_prev=0
        d=inicio
        while d<=fin:
            h=hm.get((eid,d.weekday()))
            if h and h[2] and (eid,d.isoformat()) not in ausencia:
                previstos+=minutos_horario(h[3],h[4],h[5])+minutos_horario(h[6],h[7]); dias_prev+=1
            real+=reales.get((eid,d.isoformat()),0); d+=timedelta(days=1)
        diferencia=real-previstos
        resultados.append({'id':eid,'nombre':nombre,'previstos':previstos,'reales':real,'diferencia':diferencia,'dias_previstos':dias_prev,'cumplimiento':round(real*100/previstos) if previstos else None})
    return resultados,inicio.isoformat(),fin.isoformat()

def fmt(minutos):
    signo='-' if minutos<0 else '' ; minutos=abs(int(minutos)); return f'{signo}{minutos//60} h {minutos%60} min'
