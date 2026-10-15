from datetime import datetime, timedelta

import secrets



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





empleados_bp = Blueprint(

    "empleados",

    __name__,

)





def requiere_admin():

    return "admin_id" in session





@empleados_bp.route(

    "/admin/empleados"

)

def gestionar_empleados():

    if not requiere_admin():

        return redirect("/admin/login")



    conexion = conectar_db()



    empleados = conexion.execute("""

        SELECT

            e.id,

            e.nombre,

            e.activo,

            (

                SELECT COUNT(*)

                FROM credenciales_webauthn c

                WHERE c.empleado_id = e.id

                AND c.activo = 1

            ) AS total_credenciales

        FROM empleados e

        ORDER BY e.nombre

    """).fetchall()



    conexion.close()



    return render_template(

        "empleados.html",

        empleados=empleados,

    )





@empleados_bp.route(

    "/admin/empleados/nuevo",

    methods=["POST"],

)

def nuevo_empleado():

    if not requiere_admin():

        return redirect("/admin/login")



    nombre = request.form.get(

        "nombre",

        "",

    ).strip()



    if not nombre:

        flash(

            "El nombre del empleado no puede estar vacío.",

            "error",

        )

        return redirect(

            "/admin/empleados"

        )



    conexion = conectar_db()



    conexion.execute("""

        INSERT INTO empleados (

            nombre

        )

        VALUES (?)

    """, (

        nombre,

    ))



    conexion.commit()

    conexion.close()



    flash(

        "Empleado añadido correctamente.",

        "exito",

    )



    return redirect(

        "/admin/empleados"

    )





@empleados_bp.route(

    "/admin/empleados/<int:empleado_id>/estado",

    methods=["POST"],

)

def cambiar_estado_empleado(

    empleado_id,

):

    if not requiere_admin():

        return redirect("/admin/login")



    conexion = conectar_db()



    empleado = conexion.execute("""

        SELECT activo

        FROM empleados

        WHERE id = ?

    """, (

        empleado_id,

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

    """, (

        nuevo_estado,

        empleado_id,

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





@empleados_bp.route(

    "/admin/empleados/<int:empleado_id>/editar",

    methods=["GET", "POST"],

)

def editar_empleado(

    empleado_id,

):

    if not requiere_admin():

        return redirect("/admin/login")



    conexion = conectar_db()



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

        """, (

            nombre,

            empleado_id,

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



    empleado = conexion.execute("""

        SELECT

            id,

            nombre

        FROM empleados

        WHERE id = ?

    """, (

        empleado_id,

    )).fetchone()



    conexion.close()



    if not empleado:

        return redirect(

            "/admin/empleados"

        )



    return render_template(

        "editar_empleado.html",

        empleado=empleado,

    )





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



    Solo un administrador autenticado puede

    generar esta autorización.

    """



    if not requiere_admin():

        return redirect(

            "/admin/login"

        )



    conexion = conectar_db()



    try:

        empleado = conexion.execute("""

            SELECT

                id,

                nombre,

                activo

            FROM empleados

            WHERE id = ?

        """, (

            empleado_id,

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



    return render_template(

        "autorizar_passkey.html",

        empleado=empleado,

        enlace_registro=enlace_registro,

        minutos_validez=10,

    )





@empleados_bp.route(

    "/registro-passkey/<token>"

)

def registrar_passkey(

    token,

):

    """

    Valida la autorización antes de mostrar

    el futuro proceso WebAuthn.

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

        WHERE a.token = ?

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



@empleados_bp.route(

    "/admin/empleados/<int:empleado_id>/passkeys"

)

def gestionar_passkeys(

    empleado_id,

):

    """

    Muestra las passkeys registradas para

    un empleado concreto.



    Solo puede acceder un administrador.

    """



    if not requiere_admin():

        return redirect(

            "/admin/login"

        )



    conexion = conectar_db()



    try:

        empleado = conexion.execute("""

            SELECT

                id,

                nombre,

                activo

            FROM empleados

            WHERE id = ?

        """, (

            empleado_id,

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

                id,

                nombre_dispositivo,

                fecha_registro,

                ultimo_uso,

                activo

            FROM credenciales_webauthn

            WHERE empleado_id = ?

            ORDER BY

                activo DESC,

                fecha_registro DESC,

                id DESC

        """, (

            empleado_id,

        )).fetchall()



    finally:

        conexion.close()



    return render_template(

        "passkeys_empleado.html",

        empleado=empleado,

        credenciales=credenciales,

    )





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



    De esta forma conservamos el historial y

    la trazabilidad de la credencial.

    """



    if not requiere_admin():

        return redirect(

            "/admin/login"

        )



    conexion = conectar_db()



    try:

        empleado = conexion.execute("""

            SELECT

                id,

                nombre

            FROM empleados

            WHERE id = ?

        """, (

            empleado_id,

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

                id,

                activo

            FROM credenciales_webauthn

            WHERE id = ?

            AND empleado_id = ?

        """, (

            credencial_id,

            empleado_id,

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

        """, (

            credencial_id,

            empleado_id,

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