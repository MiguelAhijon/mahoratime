import json

import secrets

from datetime import datetime, timedelta



from flask import Blueprint, current_app, jsonify, request

from webauthn import (

    generate_authentication_options,

    generate_registration_options,

    options_to_json,

    verify_authentication_response,

    verify_registration_response,

)

from webauthn.helpers import (

    base64url_to_bytes,

    bytes_to_base64url,

)

from webauthn.helpers.structs import (

    AuthenticatorSelectionCriteria,

    PublicKeyCredentialDescriptor,

    ResidentKeyRequirement,

    UserVerificationRequirement,

)



from backend.database import conectar_db

from backend.services.empresa_service import obtener_empresa_activa_por_slug



webauthn_bp = Blueprint(

    "webauthn",

    __name__,

)





def obtener_configuracion_webauthn():

    """

    Obtiene la configuración WebAuthn activa.



    Permite cambiar entre localhost, túnel HTTPS

    y producción sin modificar el código.

    """



    return (

        current_app.config["WEBAUTHN_RP_ID"],

        current_app.config["WEBAUTHN_RP_NAME"],

        current_app.config["WEBAUTHN_ORIGIN"],

    )

DURACION_DESAFIO_MINUTOS = 3





# ============================================================

# REGISTRO DE PASSKEY

# ============================================================





def obtener_autorizacion(

    conexion,

    token,

):

    return conexion.execute("""

        SELECT

            a.id,

            a.empleado_id,

            a.fecha_expiracion,

            a.usado,

            a.challenge,

            e.nombre,

            e.activo

        FROM autorizaciones_webauthn a

        JOIN empleados e

            ON e.id = a.empleado_id

        WHERE a.token = ?

    """, (

        token,

    )).fetchone()





def validar_autorizacion(

    autorizacion,

):

    if not autorizacion:

        return (

            "La autorización no existe.",

            404,

        )



    if autorizacion[3] == 1:

        return (

            "La autorización ya ha sido utilizada.",

            410,

        )



    try:

        fecha_expiracion = datetime.strptime(

            autorizacion[2],

            "%Y-%m-%d %H:%M:%S",

        )

    except (

        TypeError,

        ValueError,

    ):

        return (

            "La autorización no es válida.",

            400,

        )



    if datetime.now() > fecha_expiracion:

        return (

            "La autorización ha caducado.",

            410,

        )



    if autorizacion[6] != 1:

        return (

            "El empleado está inactivo.",

            403,

        )



    return None





@webauthn_bp.route(

    "/webauthn/registro/opciones",

    methods=["POST"],

)

def opciones_registro():

    datos = request.get_json(

        silent=True

    ) or {}



    token = str(

        datos.get(

            "token",

            "",

        )

    ).strip()



    if not token:

        return jsonify({

            "ok": False,

            "error": (

                "Falta la autorización "

                "de registro."

            ),

        }), 400



    conexion = conectar_db()



    try:

        autorizacion = obtener_autorizacion(

            conexion,

            token,

        )



        error = validar_autorizacion(

            autorizacion

        )



        if error:

            mensaje, codigo = error



            return jsonify({

                "ok": False,

                "error": mensaje,

            }), codigo



        empleado_id = autorizacion[1]

        empleado_nombre = autorizacion[5]



        credenciales = conexion.execute("""

            SELECT credential_id

            FROM credenciales_webauthn

            WHERE empleado_id = ?

            AND activo = 1

        """, (

            empleado_id,

        )).fetchall()



        credenciales_excluidas = []



        for credencial in credenciales:

            try:

                credenciales_excluidas.append(

                    PublicKeyCredentialDescriptor(

                        id=base64url_to_bytes(

                            credencial[0]

                        ),

                    )

                )

            except (

                TypeError,

                ValueError,

            ):

                continue



        opciones = generate_registration_options(

            rp_id=current_app.config["WEBAUTHN_RP_ID"],

            rp_name=current_app.config["WEBAUTHN_RP_NAME"],

             user_id=(

                f"empleado-{empleado_id}"

            ).encode("utf-8"),

            user_name=(

                empleado_nombre

        ),

            user_display_name=(

                empleado_nombre

        ),

            authenticator_selection=(

                AuthenticatorSelectionCriteria(

                    resident_key=(

                        ResidentKeyRequirement.REQUIRED

                    ),

                    user_verification=(

                        UserVerificationRequirement.REQUIRED

                    ),

                )

            ),

            exclude_credentials=(

                credenciales_excluidas

                 ),

            )     

        challenge = bytes_to_base64url(

            opciones.challenge

        )



        conexion.execute("""

            UPDATE autorizaciones_webauthn

            SET challenge = ?

            WHERE id = ?

            AND usado = 0

        """, (

            challenge,

            autorizacion[0],

        ))



        conexion.commit()



        opciones_dict = json.loads(

            options_to_json(

                opciones

            )

        )



        return jsonify({

            "ok": True,

            "publicKey": opciones_dict,

        })



    finally:

        conexion.close()





@webauthn_bp.route(

    "/webauthn/registro/verificar",

    methods=["POST"],

)

def verificar_registro():

    datos = request.get_json(

        silent=True

    ) or {}



    token = str(

        datos.get(

            "token",

            "",

        )

    ).strip()



    credencial = datos.get(

        "credential"

    )



    if not token:

        return jsonify({

            "ok": False,

            "error": (

                "Falta la autorización "

                "de registro."

            ),

        }), 400



    if not isinstance(

        credencial,

        dict,

    ):

        return jsonify({

            "ok": False,

            "error": (

                "Falta la credencial WebAuthn."

            ),

        }), 400



    conexion = conectar_db()



    try:

        autorizacion = obtener_autorizacion(

            conexion,

            token,

        )



        error = validar_autorizacion(

            autorizacion

        )



        if error:

            mensaje, codigo = error



            return jsonify({

                "ok": False,

                "error": mensaje,

            }), codigo



        challenge_guardado = (

            autorizacion[4]

        )



        if not challenge_guardado:

            return jsonify({

                "ok": False,

                "error": (

                    "No existe un challenge "

                    "de registro pendiente."

                ),

            }), 400



        try:

            verificacion = (

                verify_registration_response(

                    credential=credencial,

                    expected_challenge=(

                        base64url_to_bytes(

                            challenge_guardado

                        )

                    ),

                    expected_rp_id=current_app.config["WEBAUTHN_RP_ID"],

                    expected_origin=(

                        current_app.config["WEBAUTHN_ORIGIN"]

                    ),

                    require_user_presence=True,

                    require_user_verification=True,

                )

            )

        except Exception:

            return jsonify({

                "ok": False,

                "error": (

                    "No se pudo verificar "

                    "la passkey."

                ),

            }), 400



        if not verificacion.user_verified:

            return jsonify({

                "ok": False,

                "error": (

                    "El dispositivo no confirmó "

                    "la identidad del usuario."

                ),

            }), 400



        credential_id = bytes_to_base64url(

            verificacion.credential_id

        )



        public_key = bytes_to_base64url(

            verificacion.credential_public_key

        )



        ahora = datetime.now().strftime(

            "%Y-%m-%d %H:%M:%S"

        )



        try:

            conexion.execute(

                "BEGIN IMMEDIATE"

            )



            autorizacion_actual = (

                conexion.execute("""

                    SELECT usado

                    FROM autorizaciones_webauthn

                    WHERE id = ?

                """, (

                    autorizacion[0],

                )).fetchone()

            )



            if (

                not autorizacion_actual

                or autorizacion_actual[0] == 1

            ):

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "La autorización ya "

                        "ha sido utilizada."

                    ),

                }), 409



            conexion.execute("""

                INSERT INTO credenciales_webauthn (

                    empleado_id,

                    credential_id,

                    public_key,

                    sign_count,

                    nombre_dispositivo,

                    fecha_registro,

                    ultimo_uso,

                    activo

                )

                VALUES (?, ?, ?, ?, ?, ?, ?, 1)

            """, (

                autorizacion[1],

                credential_id,

                public_key,

                verificacion.sign_count,

                f"Passkey de {autorizacion[5]}",

                ahora,

                None,

            ))



            conexion.execute("""

                UPDATE autorizaciones_webauthn

                SET

                    usado = 1,

                    fecha_uso = ?,

                    challenge = NULL

                WHERE id = ?

                AND usado = 0

            """, (

                ahora,

                autorizacion[0],

            ))



            conexion.commit()



        except Exception:

            conexion.rollback()

            raise



        return jsonify({

            "ok": True,

            "mensaje": (

                "Passkey registrada "

                "correctamente."

            ),

        })



    finally:

        conexion.close()





# ============================================================

# AUTENTICACIÓN WEBAUTHN PARA FICHAJE

# ============================================================





def obtener_desafio_fichaje(

    conexion,

    token,

):

    return conexion.execute("""

        SELECT

            d.id,

            d.token,

            d.empleado_id,

            d.tipo,

            d.modalidad,

            d.fecha_expiracion,

            d.usado,

            d.origen,

            d.challenge,

            d.verificado,

            d.fecha_verificacion,

            d.credential_id,

            e.nombre,

            e.activo

        FROM desafios_fichaje d

        JOIN empleados e

            ON e.id = d.empleado_id

        WHERE d.token = ?

    """, (

        token,

    )).fetchone()





def validar_desafio_fichaje(

    desafio,

):

    if not desafio:

        return (

            "El desafío de fichaje no existe.",

            404,

        )



    if desafio[6] == 1:

        return (

            "El desafío de fichaje ya ha sido utilizado.",

            410,

        )



    try:

        fecha_expiracion = datetime.strptime(

            desafio[5],

            "%Y-%m-%d %H:%M:%S",

        )

    except (

        TypeError,

        ValueError,

    ):

        return (

            "El desafío de fichaje no es válido.",

            400,

        )



    if datetime.now() > fecha_expiracion:

        return (

            "El desafío de fichaje ha caducado.",

            410,

        )



    if desafio[13] != 1:

        return (

            "El empleado está inactivo.",

            403,

        )



    return None





def normalizar_empleado_id(

    valor,

):

    try:

        empleado_id = int(valor)

    except (

        TypeError,

        ValueError,

    ):

        return None



    if empleado_id <= 0:

        return None



    return empleado_id


@webauthn_bp.route(
    "/e/<slug>/webauthn/autenticacion/opciones",
    methods=["POST"],
)
def opciones_autenticacion_empresa(slug):

    conexion = conectar_db()

    try:
        empresa = obtener_empresa_activa_por_slug(
            conexion,
            slug,
        )

        if not empresa:
            return jsonify({
                "ok": False,
                "error": "La empresa no existe o está inactiva.",
            }), 404

        empresa_id = empresa[0]

    finally:
        conexion.close()

    return opciones_autenticacion(
        empresa_id=empresa_id
    )





@webauthn_bp.route(

    "/webauthn/autenticacion/opciones",

    methods=["POST"],

)

def opciones_autenticacion(empresa_id=None):

    datos = request.get_json(

        silent=True

    ) or {}



    empleado_id = normalizar_empleado_id(

        datos.get(

            "empleado_id"

        )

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



    origen = "dispositivo_personal"



    if empleado_id is None:

        return jsonify({

            "ok": False,

            "error": (

                "Debes seleccionar un empleado válido."

            ),

        }), 400



    if tipo not in (

        "entrada",

        "salida",

    ):

        return jsonify({

            "ok": False,

            "error": (

                "El tipo de fichaje no es válido."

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

                "Debes seleccionar una modalidad "

                "de trabajo válida."

            ),

        }), 400



    if tipo == "salida":

        modalidad = ""





    conexion = conectar_db()



    try:

        if empresa_id is None:

           empleado = conexion.execute("""
                SELECT id, nombre, activo
                FROM empleados
                WHERE id = ?
            """, (
                empleado_id,
            )).fetchone()

        else:

            empleado = conexion.execute("""
        SELECT id, nombre, activo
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



        credenciales = conexion.execute("""

            SELECT

                id,

                credential_id

            FROM credenciales_webauthn

            WHERE empleado_id = ?

            AND activo = 1

            ORDER BY id

        """, (

            empleado_id,

        )).fetchall()



        if not credenciales:

            return jsonify({

                "ok": False,

                "error": (

                    "Este empleado no tiene "

                    "ninguna passkey activa."

                ),

            }), 409



        credenciales_permitidas = []



        for credencial in credenciales:

            try:

                credenciales_permitidas.append(

                    PublicKeyCredentialDescriptor(

                        id=base64url_to_bytes(

                            credencial[1]

                        ),

                    )

                )

            except (

                TypeError,

                ValueError,

            ):

                continue



        if not credenciales_permitidas:

            return jsonify({

                "ok": False,

                "error": (

                    "Las passkeys registradas "

                    "para este empleado no son válidas."

                ),

            }), 409



        opciones = generate_authentication_options(

            rp_id=current_app.config["WEBAUTHN_RP_ID"],

            allow_credentials=(

                credenciales_permitidas

            ),

            user_verification=(

                UserVerificationRequirement.REQUIRED

            ),

        )



        challenge = bytes_to_base64url(

            opciones.challenge

        )



        token = secrets.token_urlsafe(

            32

        )



        ahora_dt = datetime.now()



        fecha_creacion = ahora_dt.strftime(

            "%Y-%m-%d %H:%M:%S"

        )



        fecha_expiracion = (

            ahora_dt

            + timedelta(

                minutes=DURACION_DESAFIO_MINUTOS

            )

        ).strftime(

            "%Y-%m-%d %H:%M:%S"

        )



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

                credential_id

            )

            VALUES (

                ?, ?, ?, ?, ?, ?,

                0, NULL, ?, ?, 0, NULL, NULL

            )

        """, (

            token,

            empleado_id,

            tipo,

            modalidad or None,

            fecha_creacion,

            fecha_expiracion,

            origen,

            challenge,

        ))



        conexion.commit()



        opciones_dict = json.loads(

            options_to_json(

                opciones

            )

        )



        return jsonify({

            "ok": True,

            "token": token,

            "publicKey": opciones_dict,

        })



    finally:

        conexion.close()





@webauthn_bp.route(

    "/webauthn/terminal/opciones",

    methods=["POST"],

)

def opciones_autenticacion_terminal():

    """

    Genera las opciones WebAuthn para un desafío que ya

    fue creado previamente desde el terminal compartido.



    A diferencia del fichaje personal, aquí NO se crea

    un nuevo desafio_fichaje. Se utiliza el token que

    contiene el código QR.

    """



    datos = request.get_json(

        silent=True

    ) or {}



    token = str(

        datos.get(

            "token",

            "",

        )

    ).strip()





    if not token:

        return jsonify({

            "ok": False,

            "error": (

                "Falta el token de la solicitud "

                "del terminal."

            ),

        }), 400





    conexion = conectar_db()



    try:

        desafio = obtener_desafio_fichaje(

            conexion,

            token,

        )





        error = validar_desafio_fichaje(

            desafio

        )





        if error:

            mensaje, codigo = error



            return jsonify({

                "ok": False,

                "error": mensaje,

            }), codigo





        # El token debe proceder obligatoriamente

        # del terminal compartido.



        if desafio[7] != "terminal":

            return jsonify({

                "ok": False,

                "error": (

                    "La solicitud no pertenece "

                    "al terminal compartido."

                ),

            }), 403





        if desafio[9] == 1:

            return jsonify({

                "ok": False,

                "error": (

                    "Esta solicitud ya ha sido "

                    "verificada."

                ),

            }), 409





        empleado_id = desafio[2]





        # ----------------------------------------------------

        # PASSKEYS ACTIVAS DEL EMPLEADO

        # ----------------------------------------------------



        credenciales = conexion.execute("""

            SELECT

                id,

                credential_id

            FROM credenciales_webauthn

            WHERE empleado_id = ?

            AND activo = 1

            ORDER BY id

        """, (

            empleado_id,

        )).fetchall()





        if not credenciales:

            return jsonify({

                "ok": False,

                "error": (

                    "Este empleado no tiene "

                    "ninguna passkey activa."

                ),

            }), 409





        credenciales_permitidas = []





        for credencial in credenciales:

            try:

                credenciales_permitidas.append(

                    PublicKeyCredentialDescriptor(

                        id=base64url_to_bytes(

                            credencial[1]

                        ),

                    )

                )



            except (

                TypeError,

                ValueError,

            ):

                continue





        if not credenciales_permitidas:

            return jsonify({

                "ok": False,

                "error": (

                    "Las passkeys registradas "

                    "para este empleado no son válidas."

                ),

            }), 409





        # ----------------------------------------------------

        # GENERAR CHALLENGE WEBAUTHN

        # ----------------------------------------------------



        opciones = generate_authentication_options(

            rp_id=current_app.config["WEBAUTHN_RP_ID"],

            allow_credentials=(

                credenciales_permitidas

            ),

            user_verification=(

                UserVerificationRequirement.REQUIRED

            ),

        )





        challenge = bytes_to_base64url(

            opciones.challenge

        )





        # Guardamos el challenge EN EL MISMO desafío

        # que se creó desde el terminal.



        cursor = conexion.execute("""

            UPDATE desafios_fichaje

            SET challenge = ?

            WHERE id = ?

            AND origen = 'terminal'

            AND usado = 0

            AND verificado = 0

        """, (

            challenge,

            desafio[0],

        ))





        if cursor.rowcount != 1:

            conexion.rollback()



            return jsonify({

                "ok": False,

                "error": (

                    "No se pudo preparar la "

                    "autenticación del terminal."

                ),

            }), 409





        conexion.commit()





        opciones_dict = json.loads(

            options_to_json(

                opciones

            )

        )





        return jsonify({

            "ok": True,

            "token": token,

            "empleado": {

                "id": desafio[2],

                "nombre": desafio[12],

            },

            "publicKey": opciones_dict,

        })



    finally:

        conexion.close()







@webauthn_bp.route(

    "/webauthn/autenticacion/verificar",

    methods=["POST"],

)

def verificar_autenticacion():

    datos = request.get_json(

        silent=True

    ) or {}



    token = str(

        datos.get(

            "token",

            "",

        )

    ).strip()



    credencial_cliente = datos.get(

        "credential"

    )



    if not token:

        return jsonify({

            "ok": False,

            "error": (

                "Falta el token del desafío "

                "de fichaje."

            ),

        }), 400



    if not isinstance(

        credencial_cliente,

        dict,

    ):

        return jsonify({

            "ok": False,

            "error": (

                "Falta la credencial WebAuthn."

            ),

        }), 400



    credential_id_cliente = str(

        credencial_cliente.get(

            "id",

            "",

        )

    ).strip()



    if not credential_id_cliente:

        return jsonify({

            "ok": False,

            "error": (

                "La credencial WebAuthn "

                "no contiene un identificador."

            ),

        }), 400



    conexion = conectar_db()



    try:

        desafio = obtener_desafio_fichaje(

            conexion,

            token,

        )



        error = validar_desafio_fichaje(

            desafio

        )



        if error:

            mensaje, codigo = error



            return jsonify({

                "ok": False,

                "error": mensaje,

            }), codigo



        if desafio[9] == 1:

            return jsonify({

                "ok": False,

                "error": (

                    "Este desafío ya ha sido "

                    "verificado."

                ),

            }), 409



        challenge_guardado = desafio[8]



        if not challenge_guardado:

            return jsonify({

                "ok": False,

                "error": (

                    "No existe un challenge "

                    "de autenticación pendiente."

                ),

            }), 400



        credencial_guardada = conexion.execute("""

            SELECT

                id,

                empleado_id,

                credential_id,

                public_key,

                sign_count,

                activo

            FROM credenciales_webauthn

            WHERE credential_id = ?

            AND empleado_id = ?

            AND activo = 1

        """, (

            credential_id_cliente,

            desafio[2],

        )).fetchone()



        if not credencial_guardada:

            return jsonify({

                "ok": False,

                "error": (

                    "La passkey utilizada no "

                    "pertenece al empleado "

                    "seleccionado."

                ),

            }), 403



        try:

            clave_publica = base64url_to_bytes(

                credencial_guardada[3]

            )



            verificacion = (

                verify_authentication_response(

                    credential=credencial_cliente,

                    expected_challenge=(

                        base64url_to_bytes(

                            challenge_guardado

                        )

                    ),

                    expected_rp_id=current_app.config["WEBAUTHN_RP_ID"],

                    expected_origin=(

                        current_app.config["WEBAUTHN_ORIGIN"]

                    ),

                    credential_public_key=(

                        clave_publica

                    ),

                    credential_current_sign_count=(

                        credencial_guardada[4]

                    ),

                    require_user_verification=True,

                )

            )



        except Exception:

            return jsonify({

                "ok": False,

                "error": (

                    "No se pudo verificar "

                    "la identidad mediante "

                    "la passkey."

                ),

            }), 400



        if not verificacion.user_verified:

            return jsonify({

                "ok": False,

                "error": (

                    "El dispositivo no confirmó "

                    "la identidad del usuario."

                ),

            }), 400



        credential_id_verificado = (

            bytes_to_base64url(

                verificacion.credential_id

            )

        )



        if (

            credential_id_verificado

            != credencial_guardada[2]

        ):

            return jsonify({

                "ok": False,

                "error": (

                    "La credencial verificada "

                    "no coincide con la esperada."

                ),

            }), 403



        ahora = datetime.now().strftime(

            "%Y-%m-%d %H:%M:%S"

        )



        try:

            conexion.execute(

                "BEGIN IMMEDIATE"

            )



            desafio_actual = conexion.execute("""

                SELECT

                    usado,

                    verificado,

                    fecha_expiracion

                FROM desafios_fichaje

                WHERE id = ?

            """, (

                desafio[0],

            )).fetchone()



            if not desafio_actual:

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "El desafío de fichaje "

                        "ya no existe."

                    ),

                }), 404



            if desafio_actual[0] == 1:

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "El desafío de fichaje "

                        "ya ha sido utilizado."

                    ),

                }), 409



            if desafio_actual[1] == 1:

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "El desafío de fichaje "

                        "ya ha sido verificado."

                    ),

                }), 409



            try:

                expiracion_actual = datetime.strptime(

                    desafio_actual[2],

                    "%Y-%m-%d %H:%M:%S",

                )

            except (

                TypeError,

                ValueError,

            ):

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "El desafío de fichaje "

                        "no es válido."

                    ),

                }), 400



            if datetime.now() > expiracion_actual:

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "El desafío de fichaje "

                        "ha caducado."

                    ),

                }), 410



            cursor_desafio = conexion.execute("""

                UPDATE desafios_fichaje

                SET

                    verificado = 1,

                    fecha_verificacion = ?,

                    credential_id = ?,

                    challenge = NULL

                WHERE id = ?

                AND usado = 0

                AND verificado = 0

            """, (

                ahora,

                credential_id_verificado,

                desafio[0],

            ))



            if cursor_desafio.rowcount != 1:

                conexion.rollback()



                return jsonify({

                    "ok": False,

                    "error": (

                        "No se pudo autorizar "

                        "el fichaje."

                    ),

                }), 409



            conexion.execute("""

                UPDATE credenciales_webauthn

                SET

                    sign_count = ?,

                    ultimo_uso = ?

                WHERE id = ?

                AND activo = 1

            """, (

                verificacion.new_sign_count,

                ahora,

                credencial_guardada[0],

            ))



            conexion.commit()



        except Exception:

            conexion.rollback()

            raise



        return jsonify({

            "ok": True,

            "token": token,

            "mensaje": (

                "Identidad verificada "

                "correctamente."

            ),

        })



    finally:

        conexion.close()