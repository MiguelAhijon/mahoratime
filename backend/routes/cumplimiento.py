from flask import Blueprint,redirect,render_template,request,session,url_for,flash
from backend.database import conectar_db
from backend.services.cumplimiento_service import obtener_cumplimiento,fmt
cumplimiento_bp=Blueprint('cumplimiento',__name__)
@cumplimiento_bp.route('/admin/cumplimiento')
def index():
    if not session.get('admin_id') or not session.get('empresa_id'): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try: filas,desde,hasta=obtener_cumplimiento(con,session['empresa_id'],request.args.get('desde',''),request.args.get('hasta',''))
    except ValueError as e: flash(str(e),'error'); filas,desde,hasta=obtener_cumplimiento(con,session['empresa_id'],'','')
    finally: con.close()
    totp=sum(x['previstos'] for x in filas); totr=sum(x['reales'] for x in filas)
    return render_template('cumplimiento.html',filas=filas,desde=desde,hasta=hasta,fmt=fmt,total_prev=fmt(totp),total_real=fmt(totr),total_dif=fmt(totr-totp))
