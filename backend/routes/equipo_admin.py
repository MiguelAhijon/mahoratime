from flask import Blueprint,flash,redirect,render_template,request,session,url_for
from backend.database import conectar_db
from backend.services.equipo_admin_service import ROLES,listar,crear,actualizar,asegurar_estructura
from backend.services.auditoria_service import registrar_evento
equipo_admin_bp=Blueprint('equipo_admin',__name__)
def auth(): return session.get('admin_id') and session.get('empresa_id')
def puede(con):
    asegurar_estructura(con); r=con.execute('SELECT rol FROM administradores WHERE id=? AND empresa_id=?',(session['admin_id'],session['empresa_id'])).fetchone(); return r and r[0] in ('propietario','administrador')
@equipo_admin_bp.route('/admin/equipo')
def index():
    if not auth(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        if not puede(con): flash('No tienes permiso para gestionar administradores.','error'); return redirect(url_for('admin.panel_admin'))
        filas=listar(con,session['empresa_id']); con.commit()
    finally: con.close()
    return render_template('equipo_admin.html',administradores=filas,roles=ROLES)
@equipo_admin_bp.route('/admin/equipo/nuevo',methods=['POST'])
def nuevo():
    if not auth(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        if not puede(con): raise ValueError('No tienes permiso.')
        aid=crear(con,session['empresa_id'],request.form.get('usuario'),request.form.get('email'),request.form.get('password'),request.form.get('rol')); registrar_evento(con,session['empresa_id'],session['admin_id'],'Administrador creado','administrador',aid,request.form.get('rol')); con.commit(); flash('Administrador creado.','exito')
    except ValueError as e: con.rollback(); flash(str(e),'error')
    finally: con.close()
    return redirect(url_for('equipo_admin.index'))
@equipo_admin_bp.route('/admin/equipo/<int:admin_id>',methods=['POST'])
def editar(admin_id):
    if not auth(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        if not puede(con): raise ValueError('No tienes permiso.')
        actualizar(con,session['empresa_id'],admin_id,request.form.get('rol'),request.form.get('activo')=='1',session['admin_id']); registrar_evento(con,session['empresa_id'],session['admin_id'],'Administrador actualizado','administrador',admin_id,request.form.get('rol')); con.commit(); flash('Administrador actualizado.','exito')
    except ValueError as e: con.rollback(); flash(str(e),'error')
    finally: con.close()
    return redirect(url_for('equipo_admin.index'))
