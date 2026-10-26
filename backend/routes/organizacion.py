from flask import Blueprint,flash,redirect,render_template,request,session,url_for
from sqlite3 import IntegrityError
from backend.database import conectar_db
from backend.services.organizacion_service import obtener_organizacion,crear_centro,crear_departamento,guardar_perfil
from backend.services.auditoria_service import registrar_evento
organizacion_bp=Blueprint('organizacion',__name__)
def ok(): return session.get('admin_id') and session.get('empresa_id')
@organizacion_bp.route('/admin/organizacion')
def index():
    if not ok(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try: centros,departamentos,empleados=obtener_organizacion(con,session['empresa_id'])
    finally: con.close()
    return render_template('organizacion.html',centros=centros,departamentos=departamentos,empleados=empleados)
@organizacion_bp.route('/admin/organizacion/centro',methods=['POST'])
def centro():
    if not ok(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        crear_centro(con,session['empresa_id'],request.form.get('nombre'),request.form.get('direccion'))
        registrar_evento(con,session['empresa_id'],session['admin_id'],'Centro creado','organizacion',detalle=request.form.get('nombre')); con.commit(); flash('Centro creado.','exito')
    except (ValueError,IntegrityError) as e: con.rollback(); flash(str(e) if isinstance(e,ValueError) else 'Ya existe un centro con ese nombre.','error')
    finally: con.close()
    return redirect(url_for('organizacion.index'))
@organizacion_bp.route('/admin/organizacion/departamento',methods=['POST'])
def departamento():
    if not ok(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        crear_departamento(con,session['empresa_id'],request.form.get('nombre')); registrar_evento(con,session['empresa_id'],session['admin_id'],'Departamento creado','organizacion',detalle=request.form.get('nombre')); con.commit(); flash('Departamento creado.','exito')
    except (ValueError,IntegrityError) as e: con.rollback(); flash(str(e) if isinstance(e,ValueError) else 'Ya existe ese departamento.','error')
    finally: con.close()
    return redirect(url_for('organizacion.index'))
@organizacion_bp.route('/admin/organizacion/empleado/<int:empleado_id>',methods=['POST'])
def perfil(empleado_id):
    if not ok(): return redirect(url_for('auth.login_admin'))
    con=conectar_db()
    try:
        guardar_perfil(con,session['empresa_id'],empleado_id,request.form.get('centro_id'),request.form.get('departamento_id'),request.form.get('puesto'),request.form.get('codigo'),request.form.get('fecha_alta'))
        registrar_evento(con,session['empresa_id'],session['admin_id'],'Perfil laboral actualizado','empleado',empleado_id); con.commit(); flash('Perfil laboral guardado.','exito')
    except ValueError as e: con.rollback(); flash(str(e),'error')
    finally: con.close()
    return redirect(url_for('organizacion.index'))
