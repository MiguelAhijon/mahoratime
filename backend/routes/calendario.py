from calendar import monthrange
from datetime import date
from flask import Blueprint,redirect,render_template,request,session,url_for
from backend.database import conectar_db
from backend.services.ausencias_service import asegurar_estructura_ausencias
calendario_bp=Blueprint('calendario',__name__)
@calendario_bp.route('/admin/calendario')
def index():
    if not session.get('admin_id') or not session.get('empresa_id'): return redirect(url_for('auth.login_admin'))
    hoy=date.today()
    try: year=int(request.args.get('year',hoy.year)); month=int(request.args.get('month',hoy.month)); assert 1<=month<=12 and 2020<=year<=2100
    except Exception: year,month=hoy.year,hoy.month
    primero=f'{year:04d}-{month:02d}-01'; ultimo=f'{year:04d}-{month:02d}-{monthrange(year,month)[1]:02d}'
    con=conectar_db()
    try:
        asegurar_estructura_ausencias(con)
        filas=con.execute('''SELECT a.id,e.nombre,a.tipo,a.fecha_inicio,a.fecha_fin,a.estado,a.motivo FROM ausencias a JOIN empleados e ON e.id=a.empleado_id WHERE a.empresa_id=? AND a.fecha_inicio<=? AND a.fecha_fin>=? ORDER BY a.fecha_inicio,e.nombre''',(session['empresa_id'],ultimo,primero)).fetchall()
    finally: con.close()
    return render_template('calendario.html',ausencias=filas,year=year,month=month,primero=primero,ultimo=ultimo)
