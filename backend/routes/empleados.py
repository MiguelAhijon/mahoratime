from datetime import datetime, timedelta

import base64
import io
import secrets

import qrcode


from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)


from backend.database import conectar_db
from backend.services.suscripcion_service import comprobar_alta_empleado, obtener_estado_empresa
from backend.services.empleado_cuenta_service import asegurar_estructura_cuentas_empleado, guardar_cuenta_empleado


empleados_bp = Blueprint(
    "empleados",
    __name__,
)


# ==================================================
# CONTROL DE ACCESO
# ==================================================

def requiere_admin():
    """
    Comprueba que existe una sesión administrativa
    válida y asociada a una empresa.
    """

    return (
        "admin_id" in session
        and "empresa_id" in session
    )


def obtener_empresa_actual():
    """
    Devuelve el ID de la empresa asociada
    a la sesión administrativa actual.
    """

    return session.get(
        "empresa_id"
    )


# ==================================================
# GESTIÓN DE EMPLEADOS
# ==================================================

@empleados_bp.route(
    "/admin/empleados"
)
def gestionar_empleados():

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    asegurar_estructura_cuentas_empleado(conexion)
    empleados = conexion.execute("""
        SELECT e.id,e.nombre,e.activo,
            (SELECT COUNT(*) FROM credenciales_webauthn c WHERE c.empleado_id=e.id AND c.activo=1) AS total_credenciales,
            ce.email, COALESCE(ce.activo,0)
        FROM empleados e
        LEFT JOIN cuentas_empleado ce ON ce.empleado_id=e.id AND ce.empresa_id=e.empresa_id
        WHERE e.empresa_id=? ORDER BY e.nombre
    """, (empresa_id,)).fetchall()
    from backend.services import pin_service
    pin_service.asegurar(conexion)
    pines = {r[0] for r in conexion.execute('SELECT empleado_id FROM pines_empleado WHERE empresa_id=?', (empresa_id,))}
    conexion.commit()

    estado_plan = obtener_estado_empresa(conexion, empresa_id)

    conexion.close()

    return render_template(
        "empleados.html",
        empleados=empleados,
        estado_plan=estado_plan,
        pines=pines,
    )


# ==================================================
# NUEVO EMPLEADO
# ==================================================

@empleados_bp.route(
    "/admin/empleados/nuevo",
    methods=["POST"],
)
def nuevo_empleado():

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    nombre = request.form.get(
        "nombre",
        "",
    ).strip()
    email_acceso = request.form.get("email_acceso", "").strip().lower()

    if not nombre:

        flash(
            "El nombre del empleado no puede estar vacío.",
            "error",
        )

        return redirect(
            "/admin/empleados"
        )

    conexion = conectar_db()

    try:
        comprobar_alta_empleado(conexion, empresa_id)
    except ValueError as exc:
        conexion.close()
        flash(str(exc), "error")
        return redirect("/admin/empleados")

    cursor = conexion.execute("""
        INSERT INTO empleados (nombre, empresa_id) VALUES (?, ?)
    """, (nombre, empresa_id))
    if email_acceso:
        try:
            guardar_cuenta_empleado(conexion, cursor.lastrowid, empresa_id, email_acceso)
        except ValueError as exc:
            conexion.rollback()
            conexion.close()
            flash(str(exc), "error")
            return redirect("/admin/empleados")
    conexion.commit()
    conexion.close()

    flash(
        "Empleado añadido correctamente.",
        "exito",
    )

    return redirect(
        "/admin/empleados"
    )


# ==================================================
# CAMBIAR ESTADO DEL EMPLEADO
# ==================================================

@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/estado",
    methods=["POST"],
)
def cambiar_estado_empleado(
    empleado_id,
):

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    empleado = conexion.execute("""
        SELECT activo
        FROM empleados
        WHERE id = ?
        AND empresa_id = ?
    """, (
        empleado_id,
        empresa_id,
    )).fetchone()

    if not empleado:

        conexion.close()

        flash(
            "El empleado no existe.",
            "error",
        )

        return redirect(
            "/admin/empleados"
        )

    nuevo_estado = (
        0
        if empleado[0] == 1
        else 1
    )

    conexion.execute("""
        UPDATE empleados
        SET activo = ?
        WHERE id = ?
        AND empresa_id = ?
    """, (
        nuevo_estado,
        empleado_id,
        empresa_id,
    ))

    conexion.commit()
    conexion.close()

    flash(
        "Estado del empleado actualizado.",
        "exito",
    )

    return redirect(
        "/admin/empleados"
    )


# ==================================================
# EDITAR EMPLEADO
# ==================================================

@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/editar",
    methods=["GET", "POST"],
)
def editar_empleado(
    empleado_id,
):

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    # Primero comprobamos que el empleado
    # pertenece a la empresa actual.
    empleado_existente = conexion.execute("""
        SELECT
            id,
            nombre
        FROM empleados
        WHERE id = ?
        AND empresa_id = ?
    """, (
        empleado_id,
        empresa_id,
    )).fetchone()

    if not empleado_existente:

        conexion.close()

        flash(
            "El empleado no existe.",
            "error",
        )

        return redirect(
            "/admin/empleados"
        )

    if request.method == "POST":

        nombre = request.form.get(
            "nombre",
            "",
        ).strip()

        if not nombre:

            conexion.close()

            flash(
                "El nombre no puede estar vacío.",
                "error",
            )

            return redirect(
                f"/admin/empleados/{empleado_id}/editar"
            )

        conexion.execute("""
            UPDATE empleados
            SET nombre = ?
            WHERE id = ?
            AND empresa_id = ?
        """, (
            nombre,
            empleado_id,
            empresa_id,
        ))

        conexion.commit()
        conexion.close()

        flash(
            "Empleado actualizado correctamente.",
            "exito",
        )

        return redirect(
            "/admin/empleados"
        )

    conexion.close()

    return render_template(
        "editar_empleado.html",
        empleado=empleado_existente,
    )


# ==================================================
# AUTORIZAR REGISTRO DE PASSKEY
# ==================================================

@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/passkey/autorizar",
    methods=["POST"],
)
def autorizar_passkey(
    empleado_id,
):
    """
    Genera una autorización temporal para que
    un empleado pueda registrar una passkey.

    Solo un administrador autenticado de la misma
    empresa puede generar esta autorización.
    """

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    try:

        empleado = conexion.execute("""
            SELECT
                id,
                nombre,
                activo
            FROM empleados
            WHERE id = ?
            AND empresa_id = ?
        """, (
            empleado_id,
            empresa_id,
        )).fetchone()

        if not empleado:

            flash(
                "El empleado no existe.",
                "error",
            )

            return redirect(
                "/admin/empleados"
            )

        if empleado[2] != 1:

            flash(
                "No se puede registrar una passkey "
                "para un empleado inactivo.",
                "error",
            )

            return redirect(
                "/admin/empleados"
            )

        ahora = datetime.now()

        fecha_expiracion = (
            ahora
            + timedelta(
                minutes=10
            )
        )

        token = secrets.token_urlsafe(
            32
        )

        # Invalidamos autorizaciones anteriores
        # que todavía estuvieran pendientes.
        conexion.execute("""
            UPDATE autorizaciones_webauthn
            SET
                usado = 1,
                fecha_uso = ?
            WHERE empleado_id = ?
            AND usado = 0
        """, (
            ahora.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            empleado_id,
        ))

        conexion.execute("""
            INSERT INTO autorizaciones_webauthn (
                empleado_id,
                token,
                fecha_creacion,
                fecha_expiracion,
                usado
            )
            VALUES (?, ?, ?, ?, 0)
        """, (
            empleado_id,
            token,
            ahora.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            fecha_expiracion.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        ))

        conexion.commit()

    finally:

        conexion.close()

    enlace_registro = (
        current_app.config["PUBLIC_BASE_URL"]
        + url_for(
            "empleados.registrar_passkey",
            token=token,
        )
    )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(enlace_registro)
    qr.make(fit=True)

    imagen_qr = qr.make_image(
        fill_color="black",
        back_color="white",
    )
    buffer_qr = io.BytesIO()
    imagen_qr.save(buffer_qr, format="PNG")
    qr_data_uri = (
        "data:image/png;base64,"
        + base64.b64encode(buffer_qr.getvalue()).decode("ascii")
    )

    return render_template(
        "autorizar_passkey.html",
        empleado=empleado,
        enlace_registro=enlace_registro,
        minutos_validez=10,
        qr_data_uri=qr_data_uri,
    )


# ==================================================
# REGISTRO PÚBLICO DE PASSKEY
# ==================================================

@empleados_bp.route(
    "/registro-passkey/<token>"
)
def registrar_passkey(
    token,
):
    """
    Valida la autorización temporal antes
    de mostrar el proceso WebAuthn.

    Esta ruta no requiere sesión administrativa
    porque está diseñada para abrirse desde el
    dispositivo personal del empleado.
    """

    conexion = conectar_db()

    autorizacion = conexion.execute("""
        SELECT
            a.id,
            a.empleado_id,
            a.fecha_expiracion,
            a.usado,
            e.nombre,
            e.activo
        FROM autorizaciones_webauthn a
        JOIN empleados e
            ON e.id = a.empleado_id
        JOIN empresas emp
            ON emp.id = e.empresa_id
        WHERE a.token = ?
        AND emp.activo = 1
    """, (
        token,
    )).fetchone()

    conexion.close()

    if not autorizacion:

        return render_template(
            "registro_passkey.html",
            autorizacion_valida=False,
            mensaje=(
                "La autorización no existe "
                "o ya no es válida."
            ),
        ), 404

    if autorizacion[3] == 1:

        return render_template(
            "registro_passkey.html",
            autorizacion_valida=False,
            mensaje=(
                "Esta autorización ya ha sido utilizada."
            ),
        ), 410

    fecha_expiracion = datetime.strptime(
        autorizacion[2],
        "%Y-%m-%d %H:%M:%S",
    )

    if datetime.now() > fecha_expiracion:

        return render_template(
            "registro_passkey.html",
            autorizacion_valida=False,
            mensaje=(
                "La autorización ha caducado. "
                "Solicita una nueva al administrador."
            ),
        ), 410

    if autorizacion[5] != 1:

        return render_template(
            "registro_passkey.html",
            autorizacion_valida=False,
            mensaje=(
                "El empleado está inactivo."
            ),
        ), 403

    return render_template(
        "registro_passkey.html",
        autorizacion_valida=True,
        empleado_nombre=autorizacion[4],
        token=token,
    )


# ==================================================
# GESTIONAR PASSKEYS
# ==================================================

@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/passkeys"
)
def gestionar_passkeys(
    empleado_id,
):
    """
    Muestra las passkeys registradas para
    un empleado concreto.

    El empleado debe pertenecer a la misma
    empresa que el administrador autenticado.
    """

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    try:

        empleado = conexion.execute("""
            SELECT
                id,
                nombre,
                activo
            FROM empleados
            WHERE id = ?
            AND empresa_id = ?
        """, (
            empleado_id,
            empresa_id,
        )).fetchone()

        if not empleado:

            flash(
                "El empleado no existe.",
                "error",
            )

            return redirect(
                "/admin/empleados"
            )

        credenciales = conexion.execute("""
            SELECT
                c.id,
                c.nombre_dispositivo,
                c.fecha_registro,
                c.ultimo_uso,
                c.activo
            FROM credenciales_webauthn c
            JOIN empleados e
                ON e.id = c.empleado_id
            WHERE c.empleado_id = ?
            AND e.empresa_id = ?
            ORDER BY
                c.activo DESC,
                c.fecha_registro DESC,
                c.id DESC
        """, (
            empleado_id,
            empresa_id,
        )).fetchall()

    finally:

        conexion.close()

    return render_template(
        "passkeys_empleado.html",
        empleado=empleado,
        credenciales=credenciales,
    )


# ==================================================
# REVOCAR PASSKEY
# ==================================================

@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/passkeys/<int:credencial_id>/revocar",
    methods=["POST"],
)
def revocar_passkey(
    empleado_id,
    credencial_id,
):
    """
    Revoca una passkey sin eliminarla físicamente.

    La operación solo puede realizarse sobre
    empleados pertenecientes a la empresa actual.
    """

    if not requiere_admin():
        return redirect(
            "/admin/login"
        )

    empresa_id = obtener_empresa_actual()

    conexion = conectar_db()

    try:

        empleado = conexion.execute("""
            SELECT
                id,
                nombre
            FROM empleados
            WHERE id = ?
            AND empresa_id = ?
        """, (
            empleado_id,
            empresa_id,
        )).fetchone()

        if not empleado:

            flash(
                "El empleado no existe.",
                "error",
            )

            return redirect(
                "/admin/empleados"
            )

        credencial = conexion.execute("""
            SELECT
                c.id,
                c.activo
            FROM credenciales_webauthn c
            JOIN empleados e
                ON e.id = c.empleado_id
            WHERE c.id = ?
            AND c.empleado_id = ?
            AND e.empresa_id = ?
        """, (
            credencial_id,
            empleado_id,
            empresa_id,
        )).fetchone()

        if not credencial:

            flash(
                "La passkey indicada no existe "
                "o no pertenece a este empleado.",
                "error",
            )

            return redirect(
                url_for(
                    "empleados.gestionar_passkeys",
                    empleado_id=empleado_id,
                )
            )

        if credencial[1] != 1:

            flash(
                "La passkey ya estaba revocada.",
                "error",
            )

            return redirect(
                url_for(
                    "empleados.gestionar_passkeys",
                    empleado_id=empleado_id,
                )
            )

        conexion.execute("""
            UPDATE credenciales_webauthn
            SET activo = 0
            WHERE id = ?
            AND empleado_id = ?
            AND activo = 1
            AND EXISTS (
                SELECT 1
                FROM empleados e
                WHERE e.id = ?
                AND e.empresa_id = ?
            )
        """, (
            credencial_id,
            empleado_id,
            empleado_id,
            empresa_id,
        ))

        conexion.commit()

    finally:

        conexion.close()

    flash(
        f"Passkey de {empleado[1]} revocada correctamente.",
        "exito",
    )

    return redirect(
        url_for(
            "empleados.gestionar_passkeys",
            empleado_id=empleado_id,
        )
    )

@empleados_bp.route("/admin/empleados/<int:empleado_id>/cuenta", methods=["POST"])
def configurar_cuenta_empleado(empleado_id):
    if not requiere_admin():
        return redirect("/admin/login")
    empresa_id = obtener_empresa_actual()
    email = request.form.get("email_acceso", "").strip().lower()
    conexion = conectar_db()
    try:
        guardar_cuenta_empleado(conexion, empleado_id, empresa_id, email, activo=1)
        conexion.commit()
        flash("Acceso móvil del empleado configurado correctamente.", "exito")
    except ValueError as exc:
        conexion.rollback()
        flash(str(exc), "error")
    finally:
        conexion.close()
    return redirect(url_for("empleados.gestionar_empleados"))


@empleados_bp.post('/admin/empleados/<int:empleado_id>/pin')
def generar_pin_empleado(empleado_id):
    from backend.services import pin_service
    if not requiere_admin() or session.get('admin_rol') not in ('propietario','administrador','rrhh'):
        return 'No autorizado', 403
    con = conectar_db()
    try:
        con.execute('BEGIN IMMEDIATE')
        pin_service.asegurar(con)
        pin = pin_service.generar(con, current_app.secret_key, obtener_empresa_actual(), empleado_id)
        con.commit()
        respuesta = current_app.make_response(render_template('pin_generado.html', pin=pin))
        respuesta.headers['Cache-Control'] = 'no-store'
        return respuesta
    except ValueError as exc:
        con.rollback()
        flash(str(exc), 'error')
        return redirect(url_for('empleados.gestionar_empleados'))
    finally:
        con.close()
