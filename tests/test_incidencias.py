import sqlite3
from datetime import datetime, timedelta

from conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)

from backend.services.incidencias_service import (
    cerrar_jornada_manualmente,
    obtener_historial_correcciones,
    obtener_jornadas_abiertas,
)


# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

def iniciar_sesion(client):
    """
    Inicia sesión con el administrador
    ficticio utilizado en los tests.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
    )


def insertar_entrada_abierta(
    db_path,
    fecha_hora=None,
    modalidad="presencial",
):
    """
    Inserta una entrada abierta en la
    base de datos temporal.
    """

    if fecha_hora is None:
        fecha_hora = (
            datetime.now()
            - timedelta(hours=2)
        )

    fecha = fecha_hora.strftime(
        "%d/%m/%Y"
    )

    hora = fecha_hora.strftime(
        "%H:%M:%S"
    )

    fecha_hora_texto = fecha_hora.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conexion = sqlite3.connect(
        db_path
    )

    cursor = conexion.execute("""
        INSERT INTO fichajes (
            empleado_id,
            tipo,
            fecha,
            hora,
            firma,
            fecha_hora,
            modalidad
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        1,
        "entrada",
        fecha,
        hora,
        "firma_test",
        fecha_hora_texto,
        modalidad,
    ))

    fichaje_id = cursor.lastrowid

    conexion.commit()
    conexion.close()

    return fichaje_id


def obtener_numero_fichajes(db_path):
    """
    Devuelve el número total de fichajes
    existentes en la BD temporal.
    """

    conexion = sqlite3.connect(
        db_path
    )

    total = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes
    """).fetchone()[0]

    conexion.close()

    return total


def obtener_numero_correcciones(db_path):
    """
    Devuelve el número total de registros
    del historial de auditoría.
    """

    conexion = sqlite3.connect(
        db_path
    )

    total = conexion.execute("""
        SELECT COUNT(*)
        FROM correcciones
    """).fetchone()[0]

    conexion.close()

    return total


# ==================================================
# JORNADAS ABIERTAS
# ==================================================

def test_sin_entradas_no_hay_incidencias(app):
    """
    Si no existen jornadas abiertas,
    la lista de incidencias debe estar vacía.
    """

    with app.app_context():

        incidencias = (
            obtener_jornadas_abiertas(1)
        )

    assert incidencias == []


def test_detecta_jornada_abierta(
    app,
    db_path,
):
    """
    El último fichaje de tipo entrada
    debe detectarse como jornada abierta.
    """

    fichaje_id = insertar_entrada_abierta(
        db_path
    )

    with app.app_context():

        incidencias = (
            obtener_jornadas_abiertas(1)
        )

    assert len(incidencias) == 1

    incidencia = incidencias[0]

    assert incidencia["empleado_id"] == 1
    assert incidencia["nombre"] == "Empleado Test"
    assert incidencia["fichaje_id"] == fichaje_id
    assert incidencia["modalidad"] == "presencial"

    assert "tiempo_abierto" in incidencia


def test_salida_cierra_incidencia(
    app,
    db_path,
):
    """
    Si el último fichaje es una salida,
    ya no debe existir jornada abierta.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=3)
    )

    insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        + timedelta(hours=2)
    )

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        INSERT INTO fichajes (
            empleado_id,
            tipo,
            fecha,
            hora,
            firma,
            fecha_hora,
            modalidad
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        1,
        "salida",
        salida.strftime("%d/%m/%Y"),
        salida.strftime("%H:%M:%S"),
        "firma_test",
        salida.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "presencial",
    ))

    conexion.commit()
    conexion.close()

    with app.app_context():

        incidencias = (
            obtener_jornadas_abiertas(1)
        )

    assert incidencias == []


# ==================================================
# VALIDACIONES DE CIERRE MANUAL
# ==================================================

def test_rechaza_fecha_u_hora_vacia(
    app,
    db_path,
):
    """
    Fecha y hora son obligatorias
    para cerrar una jornada.
    """

    fichaje_id = insertar_entrada_abierta(
        db_path
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                            empresa_id=1,
                fecha_salida="",
                hora_salida="",
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "Debes indicar la fecha y la hora de salida."
    )

    assert obtener_numero_fichajes(
        db_path
    ) == 1


def test_rechaza_motivo_vacio(
    app,
    db_path,
):
    """
    Toda corrección administrativa
    debe incluir un motivo.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=2)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        + timedelta(hours=1)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo="",
            )
        )

    assert correcto is False

    assert mensaje == (
        "Debes indicar el motivo de la corrección."
    )


def test_rechaza_motivo_demasiado_corto(
    app,
    db_path,
):
    """
    El motivo debe tener una descripción
    mínima suficiente.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=2)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        + timedelta(hours=1)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo="Error",
            )
        )

    assert correcto is False

    assert mensaje == (
        "El motivo debe ser más descriptivo."
    )


def test_rechaza_fecha_invalida(
    app,
    db_path,
):
    """
    Una fecha inexistente debe rechazarse.
    """

    fichaje_id = insertar_entrada_abierta(
        db_path
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                                empresa_id=1,
                fecha_salida="2026-99-99",
                hora_salida="15:00",
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "La fecha u hora introducida no es válida."
    )


def test_rechaza_entrada_inexistente(app):
    """
    No puede cerrarse manualmente
    un fichaje que no existe.
    """

    salida = (
        datetime.now()
        - timedelta(minutes=30)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=99999,
                administrador_id=1,
                            empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
    "La entrada indicada no existe "
    "o no pertenece a tu empresa."
)


def test_rechaza_jornada_que_ya_no_esta_abierta(
    app,
    db_path,
):
    """
    Una entrada que ya tiene una acción
    posterior no puede corregirse otra vez.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=3)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida_existente = (
        entrada
        + timedelta(hours=1)
    )

    conexion = sqlite3.connect(
        db_path
    )

    conexion.execute("""
        INSERT INTO fichajes (
            empleado_id,
            tipo,
            fecha,
            hora,
            firma,
            fecha_hora,
            modalidad
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        1,
        "salida",
        salida_existente.strftime(
            "%d/%m/%Y"
        ),
        salida_existente.strftime(
            "%H:%M:%S"
        ),
        "firma_test",
        salida_existente.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "presencial",
    ))

    conexion.commit()
    conexion.close()

    nueva_salida = (
        entrada
        + timedelta(hours=2)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                empresa_id=1,
                fecha_salida=nueva_salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=nueva_salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "Esta jornada ya no está abierta."
    )


def test_rechaza_salida_anterior_a_entrada(
    app,
    db_path,
):
    """
    Una salida administrativa debe ser
    posterior al fichaje de entrada.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=2)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        - timedelta(minutes=30)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "La salida debe ser posterior a la entrada."
    )


def test_rechaza_salida_en_el_futuro(
    app,
    db_path,
):
    """
    No debe permitirse crear una salida
    administrativa futura.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=1)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        datetime.now()
        + timedelta(hours=1)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "No puedes registrar una salida en el futuro."
    )


def test_rechaza_jornada_superior_24_horas(
    app,
    db_path,
):
    """
    Una corrección no puede generar
    una jornada superior a 24 horas.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=26)
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        datetime.now()
        - timedelta(minutes=30)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "Corrección administrativa "
                    "de prueba."
                ),
            )
        )

    assert correcto is False

    assert mensaje == (
        "La jornada corregida no puede "
        "superar las 24 horas."
    )


# ==================================================
# CIERRE CORRECTO Y AUDITORÍA
# ==================================================

def test_cierra_jornada_manualmente(
    app,
    db_path,
):
    """
    Una corrección válida debe crear
    una salida administrativa.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=3)
    ).replace(
        second=0,
        microsecond=0,
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
        modalidad="teletrabajo",
    )

    salida = (
        entrada
        + timedelta(hours=2)
    )

    with app.app_context():

        correcto, mensaje = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=(
                    "El empleado olvidó "
                    "registrar la salida."
                ),
            )
        )

    assert correcto is True

    assert (
        "Salida manual registrada correctamente."
        in mensaje
    )

    conexion = sqlite3.connect(
        db_path
    )

    salida_guardada = conexion.execute("""
        SELECT
            empleado_id,
            tipo,
            firma,
            modalidad
        FROM fichajes
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    conexion.close()

    assert salida_guardada == (
        1,
        "salida",
        None,
        "teletrabajo",
    )


def test_cierre_manual_genera_auditoria(
    app,
    db_path,
):
    """
    Toda salida manual debe quedar registrada
    en el historial de correcciones.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=3)
    ).replace(
        second=0,
        microsecond=0,
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        + timedelta(hours=2)
    )

    motivo = (
        "El empleado olvidó registrar "
        "correctamente la salida."
    )

    with app.app_context():

        correcto, _ = (
            cerrar_jornada_manualmente(
                fichaje_id=fichaje_id,
                administrador_id=1,
                                empresa_id=1,
                fecha_salida=salida.strftime(
                    "%Y-%m-%d"
                ),
                hora_salida=salida.strftime(
                    "%H:%M"
                ),
                motivo=motivo,
            )
        )

    assert correcto is True

    assert obtener_numero_correcciones(
        db_path
    ) == 1

    conexion = sqlite3.connect(
        db_path
    )

    correccion = conexion.execute("""
        SELECT
            administrador_id,
            accion,
            motivo
        FROM correcciones
        LIMIT 1
    """).fetchone()

    conexion.close()

    assert correccion == (
        1,
        "Salida añadida manualmente",
        motivo,
    )


def test_historial_correcciones(
    app,
    db_path,
):
    """
    El historial debe devolver las
    correcciones realizadas.
    """

    entrada = (
        datetime.now()
        - timedelta(hours=3)
    ).replace(
        second=0,
        microsecond=0,
    )

    fichaje_id = insertar_entrada_abierta(
        db_path,
        fecha_hora=entrada,
    )

    salida = (
        entrada
        + timedelta(hours=2)
    )

    motivo = (
        "Corrección realizada por "
        "olvido del empleado."
    )

    with app.app_context():

        cerrar_jornada_manualmente(
            fichaje_id=fichaje_id,
            administrador_id=1,
                            empresa_id=1,
            fecha_salida=salida.strftime(
                "%Y-%m-%d"
            ),
            hora_salida=salida.strftime(
                "%H:%M"
            ),
            motivo=motivo,
        )

        historial = (
            obtener_historial_correcciones(1)
        )

    assert len(historial) == 1

    assert historial[0][1] == "Empleado Test"
    assert historial[0][2] == (
        "Salida añadida manualmente"
    )
    assert historial[0][3] == motivo


# ==================================================
# RUTAS WEB
# ==================================================

def test_incidencias_requiere_autenticacion(
    client,
):
    """
    El panel de incidencias debe estar
    protegido por autenticación.
    """

    respuesta = client.get(
        "/admin/incidencias",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_incidencias_accesible_con_admin(
    client,
):
    """
    Un administrador autenticado debe
    acceder al panel de incidencias.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/incidencias"
    )

    assert respuesta.status_code == 200


def test_cerrar_incidencia_requiere_autenticacion(
    client,
):
    """
    La acción de cierre manual también
    debe estar protegida.
    """

    respuesta = client.post(
        "/admin/incidencias/1/cerrar",
        data={
            "fecha_salida": "2026-10-09",
            "hora_salida": "12:00",
            "motivo": (
                "Corrección administrativa "
                "de prueba."
            ),
        },
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]