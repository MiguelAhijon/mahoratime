from datetime import datetime

from flask import Blueprint, jsonify, request

from webauthn import (
    generate_registration_options,
    options_to_json,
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


webauthn_bp = Blueprint(
    "webauthn",
    __name__,
)


RP_ID = "localhost"
RP_NAME = "MAIS Control Horario"
EXPECTED_ORIGIN = "http://localhost:5000"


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

        opciones = (
            generate_registration_options(
                rp_id=RP_ID,
                rp_name=RP_NAME,
                user_id=(
                    f"empleado-{empleado_id}"
                ).encode("utf-8"),
                user_name=(
                    f"empleado-{empleado_id}"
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

        import json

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
                    expected_rp_id=RP_ID,
                    expected_origin=(
                        EXPECTED_ORIGIN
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

        credential_id = (
            bytes_to_base64url(
                verificacion.credential_id
            )
        )

        public_key = (
            bytes_to_base64url(
                verificacion.credential_public_key
            )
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
                "Passkey",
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