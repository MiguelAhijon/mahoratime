import io

import secrets

from datetime import datetime, timedelta



import qrcode



from flask import (

    Blueprint,

    current_app,

    jsonify,

    render_template,

    request,

    send_file,

    url_for,

)

from backend.database import conectar_db

from backend.services.terminal_service import (
    obtener_terminal_por_token,
)




terminal_bp = Blueprint(

    "terminal",

    __name__,

)





DURACION_SOLICITUD_MINUTOS = 3





# ============================================================

# FUNCIONES AUXILIARES

# ============================================================



def normalizar_empleado_id(valor):

    try:

        empleado_id = int(valor)



    except (TypeError, ValueError):

        return None



    if empleado_id <= 0:

        return None



    return empleado_id





# ============================================================

# PÁGINA DEL TERMINAL

# ============================================================

@terminal_bp.route(
    "/terminal/<token_terminal>",
    methods=["GET"],
)
def pagina_terminal(token_terminal):
    """
    Muestra la interfaz de un terminal compartido.

    El token identifica de forma segura el terminal
    y permite conocer la empresa a la que pertenece.
    """

    token_terminal = str(
        token_terminal
    ).strip()

    if not token_terminal:
        return (
            "El terminal no es válido.",
            404,
        )

    conexion = conectar_db()

    try:
        terminal = obtener_terminal_por_token(
            conexion,
            token_terminal,
        )

        if terminal is None:
            return (
                "El terminal no existe o está desactivado.",
                404,
            )

        empresa_id = terminal[1]

        empleados = conexion.execute("""
            SELECT
                e.id,
                e.nombre,
                (
                    SELECT f.tipo
                    FROM fichajes f
                    WHERE f.empleado_id = e.id
                    ORDER BY f.id DESC
                    LIMIT 1
                ) AS ultimo_tipo,
                (
                    SELECT f.modalidad
                    FROM fichajes f
                    WHERE f.empleado_id = e.id
                    ORDER BY f.id DESC
                    LIMIT 1
                ) AS ultima_modalidad
            FROM empleados e
            WHERE e.activo = 1
            AND e.empresa_id = ?
            ORDER BY e.nombre
        """, (
            empresa_id,
        )).fetchall()

        return render_template(
            "terminal.html",
            empleados=empleados,
            terminal_token=token_terminal,
            terminal_nombre=terminal[2],
        )

    finally:
        conexion.close()



# ============================================================

# CREAR DESAFÍO DEL TERMINAL

# ============================================================



@terminal_bp.route(
    "/terminal/<token_terminal>/desafio",
    methods=["POST"],
)
def crear_desafio_terminal(token_terminal):

    """

    Crea una solicitud temporal iniciada desde el

    terminal compartido.



    La solicitud todavía NO está verificada.



    El origen se establece exclusivamente desde el

    servidor como 'terminal'.

    """



    datos = request.get_json(

        silent=True

    ) or {}



    empleado_id = normalizar_empleado_id(

        datos.get("empleado_id")

    )



    tipo = str(

        datos.get(

            "tipo",

            "",

        )

    ).strip().lower()



    modalidad = str(

        datos.get(

            "modalidad",

            "",

        )

    ).strip().lower()





    # --------------------------------------------------------

    # VALIDACIONES

    # --------------------------------------------------------



    if empleado_id is None:

        return jsonify({

            "ok": False,

            "error": (

                "Debes seleccionar "

                "un empleado válido."

            ),

        }), 400





    if tipo not in (

        "entrada",

        "salida",

    ):

        return jsonify({

            "ok": False,

            "error": (

                "El tipo de fichaje "

                "no es válido."

            ),

        }), 400





    if (

        tipo == "entrada"

        and modalidad not in (

            "presencial",

            "teletrabajo",

        )

    ):

        return jsonify({

            "ok": False,

            "error": (

                "Debes seleccionar una "

                "modalidad de trabajo válida."

            ),

        }), 400





    if tipo == "salida":

        modalidad = ""





    conexion = conectar_db()



    try:

        # ----------------------------------------------------

        # TERMINAL

        # ----------------------------------------------------



        terminal = obtener_terminal_por_token(

            conexion,

            token_terminal,

        )



        if terminal is None:

            return jsonify({

                "ok": False,

                "error": (

                    "El terminal no existe "

                    "o está desactivado."

                ),

            }), 404



        empresa_id = terminal[1]



        # ----------------------------------------------------

        # EMPLEADO

        # ----------------------------------------------------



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

            return jsonify({

                "ok": False,

                "error": (

                    "El empleado seleccionado "

                    "no existe."

                ),

            }), 404





        if empleado[2] != 1:

            return jsonify({

                "ok": False,

                "error": (

                    "El empleado está inactivo."

                ),

            }), 403





        # ----------------------------------------------------

        # COMPROBAR PASSKEY ACTIVA

        # ----------------------------------------------------



        credenciales_activas = (

            conexion.execute("""

                SELECT COUNT(*)

                FROM credenciales_webauthn

                WHERE empleado_id = ?

                AND activo = 1

            """, (

                empleado_id,

            )).fetchone()[0]

        )





        if credenciales_activas == 0:

            return jsonify({

                "ok": False,

                "error": (

                    "Este empleado no tiene "

                    "ninguna passkey activa."

                ),

            }), 409





        # ----------------------------------------------------

        # CREAR TOKEN

        # ----------------------------------------------------



        token = secrets.token_urlsafe(32)



        ahora = datetime.now()



        fecha_creacion = ahora.strftime(

            "%Y-%m-%d %H:%M:%S"

        )



        fecha_expiracion = (

            ahora

            + timedelta(

                minutes=DURACION_SOLICITUD_MINUTOS

            )

        ).strftime(

            "%Y-%m-%d %H:%M:%S"

        )





        # ----------------------------------------------------

        # GUARDAR SOLICITUD

        # ----------------------------------------------------



        conexion.execute("""
            INSERT INTO desafios_fichaje (
                token,
                empleado_id,
                tipo,
                modalidad,
                fecha_creacion,
                fecha_expiracion,
                usado,
                fecha_uso,
                origen,
                challenge,
                verificado,
                fecha_verificacion,
                credential_id,
                terminal_id
            )
            VALUES (
                ?, ?, ?, ?, ?, ?,
                0,
                NULL,
                'terminal',
                NULL,
                0,
                NULL,
                NULL,
                ?
            )
        """, (
            token,
            empleado_id,
            tipo,
            modalidad or None,
            fecha_creacion,
            fecha_expiracion,
            terminal[0],
        ))



        conexion.commit()





        # ----------------------------------------------------

        # URLS DE LA SOLICITUD

        # ----------------------------------------------------



        url_autorizacion = (
            current_app.config["PUBLIC_BASE_URL"]
            + url_for(
                "terminal.autorizar_desafio_terminal",
                token=token,
            )
        )



        url_qr = url_for(

            "terminal.qr_desafio_terminal",

            token=token,

        )



        url_estado = url_for(

            "terminal.estado_desafio_terminal",

            token=token,

        )





        return jsonify({

            "ok": True,

            "token": token,

            "empleado": {

                "id": empleado[0],

                "nombre": empleado[1],

            },

            "tipo": tipo,

            "modalidad": (

                modalidad or None

            ),

            "expira_en_segundos": (

                DURACION_SOLICITUD_MINUTOS

                * 60

            ),

            "url_autorizacion": (

                url_autorizacion

            ),

            "url_qr": (

                url_qr

            ),

            "url_estado": (

                url_estado

            ),

        })



    finally:

        conexion.close()





# ============================================================

# PÁGINA DE AUTORIZACIÓN DEL MÓVIL

# ============================================================



@terminal_bp.route(

    "/terminal/desafio/<token>/autorizar",

    methods=["GET"],

)

def autorizar_desafio_terminal(token):

    """

    Página que abrirá el teléfono al escanear el QR.



    En esta fase muestra la información de la solicitud.

    La autenticación WebAuthn móvil se conectará después.

    """



    token = str(

        token

    ).strip()



    if not token:

        return (

            "La autorización no es válida.",

            400,

        )





    conexion = conectar_db()



    try:

        desafio = conexion.execute("""

            SELECT

                d.empleado_id,

                d.tipo,

                d.modalidad,

                d.fecha_expiracion,

                d.usado,

                d.verificado,

                e.nombre

            FROM desafios_fichaje d

            JOIN empleados e

                ON e.id = d.empleado_id

            WHERE d.token = ?

            AND d.origen = 'terminal'

        """, (

            token,

        )).fetchone()





        if not desafio:

            return (

                "La autorización no existe.",

                404,

            )





        try:

            fecha_expiracion = datetime.strptime(

                desafio[3],

                "%Y-%m-%d %H:%M:%S",

            )



        except (TypeError, ValueError):

            return (

                "La autorización no es válida.",

                400,

            )





        if datetime.now() > fecha_expiracion:

            return (

                "La autorización ha caducado.",

                410,

            )





        if desafio[4] == 1:

            return (

                "La autorización ya ha sido utilizada.",

                410,

            )





        return render_template(

            "autorizar_terminal.html",

            token=token,

            empleado_id=desafio[0],

            empleado_nombre=desafio[6],

            tipo=desafio[1],

            modalidad=desafio[2],

            ya_verificado=(

                desafio[5] == 1

            ),

        )



    finally:

        conexion.close()





# ============================================================

# GENERAR CÓDIGO QR

# ============================================================



@terminal_bp.route(

    "/terminal/desafio/<token>/qr",

    methods=["GET"],

)

def qr_desafio_terminal(token):

    """

    Genera dinámicamente el código QR correspondiente

    a una solicitud válida del terminal.



    La imagen se genera en memoria y no se almacena

    físicamente en el servidor.

    """



    token = str(

        token

    ).strip()



    if not token:

        return (

            "La solicitud no es válida.",

            400,

        )





    conexion = conectar_db()



    try:

        desafio = conexion.execute("""

            SELECT

                fecha_expiracion,

                usado

            FROM desafios_fichaje

            WHERE token = ?

            AND origen = 'terminal'

        """, (

            token,

        )).fetchone()





        if not desafio:

            return (

                "La solicitud no existe.",

                404,

            )





        try:

            fecha_expiracion = datetime.strptime(

                desafio[0],

                "%Y-%m-%d %H:%M:%S",

            )



        except (TypeError, ValueError):

            return (

                "La solicitud no es válida.",

                400,

            )





        if datetime.now() > fecha_expiracion:

            return (

                "La solicitud ha caducado.",

                410,

            )





        if desafio[1] == 1:

            return (

                "La solicitud ya ha sido utilizada.",

                410,

            )





        # ----------------------------------------------------

        # URL QUE SE INTRODUCE EN EL QR

        # ----------------------------------------------------



        url_autorizacion = (
            current_app.config["PUBLIC_BASE_URL"]
            + url_for(
                "terminal.autorizar_desafio_terminal",
                token=token,
            )
        )





        # ----------------------------------------------------

        # GENERAR QR

        # ----------------------------------------------------



        qr = qrcode.QRCode(

            version=None,

            error_correction=(

                qrcode.constants.ERROR_CORRECT_M

            ),

            box_size=8,

            border=4,

        )



        qr.add_data(

            url_autorizacion

        )



        qr.make(

            fit=True

        )



        imagen = qr.make_image(

            fill_color="black",

            back_color="white",

        )





        # ----------------------------------------------------

        # GUARDAR TEMPORALMENTE EN MEMORIA

        # ----------------------------------------------------



        buffer = io.BytesIO()



        imagen.save(

            buffer,

            format="PNG",

        )



        buffer.seek(0)





        return send_file(

            buffer,

            mimetype="image/png",

            max_age=0,

        )



    finally:

        conexion.close()





# ============================================================

# CONSULTAR ESTADO DEL DESAFÍO

# ============================================================



@terminal_bp.route(

    "/terminal/desafio/<token>/estado",

    methods=["GET"],

)

def estado_desafio_terminal(token):

    """

    Permite al terminal consultar periódicamente el estado

    de la solicitud mientras espera la verificación móvil.

    """



    token = str(

        token

    ).strip()





    if not token:

        return jsonify({

            "ok": False,

            "error": (

                "El token no es válido."

            ),

        }), 400





    conexion = conectar_db()



    try:

        desafio = conexion.execute("""

            SELECT

                d.empleado_id,

                d.tipo,

                d.modalidad,

                d.fecha_expiracion,

                d.usado,

                d.verificado,

                d.credential_id,

                d.origen,

                e.nombre

            FROM desafios_fichaje d

            JOIN empleados e

                ON e.id = d.empleado_id

            WHERE d.token = ?

            AND d.origen = 'terminal'

        """, (

            token,

        )).fetchone()





        if not desafio:

            return jsonify({

                "ok": False,

                "error": (

                    "La solicitud de terminal "

                    "no existe."

                ),

            }), 404





        try:

            fecha_expiracion = (

                datetime.strptime(

                    desafio[3],

                    "%Y-%m-%d %H:%M:%S",

                )

            )



        except (TypeError, ValueError):

            return jsonify({

                "ok": False,

                "error": (

                    "La solicitud de terminal "

                    "no es válida."

                ),

            }), 400





        caducado = (

            datetime.now()

            > fecha_expiracion

        )





        # ----------------------------------------------------

        # ESTADO

        # ----------------------------------------------------



        if desafio[4] == 1:

            estado = "usado"



        elif caducado:

            estado = "caducado"



        elif desafio[5] == 1:

            estado = "verificado"



        else:

            estado = "pendiente"





        return jsonify({

            "ok": True,

            "estado": estado,

            "empleado": {

                "id": desafio[0],

                "nombre": desafio[8],

            },

            "tipo": desafio[1],

            "modalidad": desafio[2],

            "verificado": (

                desafio[5] == 1

            ),

            "usado": (

                desafio[4] == 1

            ),

        })



    finally:

        conexion.close()
