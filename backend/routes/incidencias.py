from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
)

from backend.services.incidencias_service import (
    cerrar_jornada_manualmente,
    obtener_historial_correcciones,
    obtener_jornadas_abiertas,
)


incidencias_bp = Blueprint(
    "incidencias",
    __name__
)


@incidencias_bp.route("/admin/incidencias")
def incidencias():

    if (
        "admin_id" not in session
        or "empresa_id" not in session
    ):
        return redirect("/admin/login")

    empresa_id = session["empresa_id"]

    jornadas_abiertas = obtener_jornadas_abiertas(
        empresa_id
    )

    correcciones = obtener_historial_correcciones(
        empresa_id
    )

    from backend.services.cierre_automatico_service import datos_cierre
    limite, pendientes = datos_cierre(empresa_id)
    from backend.database import conectar_db
    from backend.services.descansos_service import asegurar
    con = conectar_db()
    try:
        asegurar(con)
        pago = con.execute('SELECT remunerado FROM configuracion_descansos WHERE empresa_id=?',(empresa_id,)).fetchone()
        descansos = con.execute('SELECT e.nombre,d.inicio,d.fin,d.remunerado,d.cierre_sistema FROM descansos d JOIN empleados e ON e.id=d.empleado_id AND e.empresa_id=d.empresa_id WHERE d.empresa_id=? ORDER BY d.id DESC LIMIT 100',(empresa_id,)).fetchall()
        con.commit()
    finally:
        con.close()
    return render_template(
        "incidencias.html",
        incidencias=jornadas_abiertas,
        correcciones=correcciones,
        descansos=descansos, pago_descanso=bool(pago and pago[0]),
        limite_cierre=limite, pendientes_cierre=pendientes,
    )


@incidencias_bp.route(
    "/admin/incidencias/<int:fichaje_id>/cerrar",
    methods=["POST"]
)
def cerrar_incidencia(fichaje_id):

    if (
        "admin_id" not in session
        or "empresa_id" not in session
    ):
        return redirect("/admin/login")

    fecha_salida = request.form.get(
        "fecha_salida",
        ""
    )

    hora_salida = request.form.get(
        "hora_salida",
        ""
    )

    motivo = request.form.get(
        "motivo",
        ""
    )

    correcto, mensaje = cerrar_jornada_manualmente(
        fichaje_id=fichaje_id,
        administrador_id=session["admin_id"],
        empresa_id=session["empresa_id"],
        fecha_salida=fecha_salida,
        hora_salida=hora_salida,
        motivo=motivo,
    )

    if correcto:
        flash(
            mensaje,
            "exito"
        )

    else:
        flash(
            mensaje,
            "error"
        )

    return redirect("/admin/incidencias")

@incidencias_bp.route('/admin/incidencias/configurar-cierre', methods=['POST'])
def configurar_cierre():
    if not session.get('admin_id') or not session.get('empresa_id') or session.get('admin_rol') not in ('propietario','administrador'):
        return redirect('/admin/incidencias')
    from backend.database import conectar_db
    from backend.services.cierre_automatico_service import datos_cierre
    try:
        minutos = int(request.form.get('minutos', '600')) if request.form.get('activar') else 0
        if not 0 <= minutos <= 1440 or (request.form.get('activar') and minutos == 0):
            raise ValueError()
    except ValueError:
        flash('Introduce un límite entre 1 y 1440 minutos.', 'error')
        return redirect('/admin/incidencias')
    datos_cierre(session['empresa_id'])
    con = conectar_db()
    try:
        with con:
            con.execute('INSERT INTO configuracion_cierre(empresa_id,minutos) VALUES (?,?) ON CONFLICT(empresa_id) DO UPDATE SET minutos=excluded.minutos',(session['empresa_id'],minutos))
    finally:
        con.close()
    flash('Configuración guardada.', 'exito')
    return redirect('/admin/incidencias')


@incidencias_bp.route('/admin/incidencias/descansos', methods=['POST'])
def configurar_descansos():
    from backend.database import conectar_db
    from backend.services.descansos_service import asegurar
    from flask import abort
    if not session.get('admin_id') or not session.get('empresa_id') or session.get('admin_rol') not in ('propietario','administrador'):
        abort(403)
    con=conectar_db()
    try:
        asegurar(con)
        con.execute('INSERT INTO configuracion_descansos(empresa_id,remunerado) VALUES (?,?) ON CONFLICT(empresa_id) DO UPDATE SET remunerado=excluded.remunerado',(session['empresa_id'],int(request.form.get('remunerado')=='1')))
        con.commit()
    finally:
        con.close()
    return redirect('/admin/incidencias')
