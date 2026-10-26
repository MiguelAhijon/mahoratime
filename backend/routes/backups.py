from flask import Blueprint, flash, redirect, render_template, request, send_file, session, url_for
from backend.database import conectar_db
from backend.services.tenant_backup_service import crear_backup_empresa, listar_backups_empresa, obtener_ruta_backup_empresa, restaurar_backup_empresa

backups_bp=Blueprint('backups',__name__)

def requiere_admin(): return 'admin_id' in session and 'empresa_id' in session

@backups_bp.route('/admin/backups')
def backups():
    if not requiere_admin(): return redirect('/admin/login')
    return render_template('backups.html',copias=listar_backups_empresa(session['empresa_id']))

@backups_bp.route('/admin/backups/crear',methods=['POST'])
def crear_backup_manual():
    if not requiere_admin(): return redirect('/admin/login')
    c=conectar_db()
    try: ruta=crear_backup_empresa(c,session['empresa_id']); flash(f'Copia de empresa creada: {ruta.name}','exito')
    except Exception as exc: flash(f'No se pudo crear la copia: {exc}','error')
    finally: c.close()
    return redirect(url_for('backups.backups'))

@backups_bp.route('/admin/backups/descargar/<path:nombre>')
def descargar(nombre):
    if not requiere_admin(): return redirect('/admin/login')
    try: ruta=obtener_ruta_backup_empresa(session['empresa_id'],nombre)
    except ValueError as exc: flash(str(exc),'error'); return redirect(url_for('backups.backups'))
    return send_file(ruta,as_attachment=True,download_name=ruta.name)

@backups_bp.route('/admin/backups/restaurar',methods=['POST'])
def restaurar():
    if not requiere_admin(): return redirect('/admin/login')
    c=conectar_db()
    try:
        restaurar_backup_empresa(c,session['empresa_id'],request.form.get('backup','')); c.commit(); flash('Copia restaurada correctamente. Se creó una copia de seguridad previa.','exito')
    except Exception as exc: c.rollback(); flash(f'No se pudo restaurar la copia: {exc}','error')
    finally: c.close()
    return redirect(url_for('backups.backups'))
