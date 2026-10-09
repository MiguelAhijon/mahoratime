import sqlite3
from io import BytesIO

from openpyxl import load_workbook

from conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)

from backend.services.informes_service import (
    calcular_resumen_empleados,
    calcular_resumen_general,
    formatear_duracion,
)


# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

def iniciar_sesion(client):
    """
    Inicia sesión con el administrador ficticio.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
    )


def insertar_jornada_completa(
    db_path,
    empleado_id=1,
    fecha="09/10/2026",
    fecha_iso="2026-10-09",
    hora_entrada="08:00:00",
    hora_salida="12:30:00",
    modalidad="presencial",
):
    """
    Inserta una entrada y una salida para que
    el sistema pueda calcular una jornada.
    """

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
        empleado_id,
        "entrada",
        fecha,
        hora_entrada,
        "firma_test",
        f"{fecha_iso} {hora_entrada}",
        modalidad,
    ))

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
        empleado_id,
        "salida",
        fecha,
        hora_salida,
        "firma_test",
        f"{fecha_iso} {hora_salida}",
        modalidad,
    ))

    conexion.commit()
    conexion.close()


def jornadas_ejemplo():
    """
    Jornadas ficticias para probar
    los cálculos de informes.
    """

    return [
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha_iso": "2026-10-08",
            "modalidad": "presencial",
            "segundos_totales": 14400,
        },
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha_iso": "2026-10-08",
            "modalidad": "teletrabajo",
            "segundos_totales": 7200,
        },
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha_iso": "2026-10-09",
            "modalidad": "presencial",
            "segundos_totales": 28800,
        },
        {
            "empleado_id": 2,
            "nombre": "Empleado Dos",
            "fecha_iso": "2026-10-09",
            "modalidad": "teletrabajo",
            "segundos_totales": 18000,
        },
    ]


# ==================================================
# FORMATEO DE DURACIÓN
# ==================================================

def test_formatear_duracion():
    """
    Los segundos deben convertirse
    correctamente a horas y minutos.
    """

    assert (
        formatear_duracion(16200)
        == "4 h 30 min"
    )


def test_formatear_duracion_cero():
    """
    Cero segundos debe representarse
    correctamente.
    """

    assert (
        formatear_duracion(0)
        == "0 h 0 min"
    )


def test_formatear_duracion_negativa():
    """
    Una duración negativa debe quedar
    limitada a cero.
    """

    assert (
        formatear_duracion(-500)
        == "0 h 0 min"
    )


# ==================================================
# RESUMEN POR EMPLEADO
# ==================================================

def test_resumen_empleados_separa_empleados():
    """
    Cada empleado debe tener
    su propio resumen.
    """

    resumen = calcular_resumen_empleados(
        jornadas_ejemplo()
    )

    assert len(resumen) == 2

    nombres = {
        empleado["nombre"]
        for empleado in resumen
    }

    assert nombres == {
        "Empleado Uno",
        "Empleado Dos",
    }


def test_resumen_empleado_calcula_dias():
    """
    Varios tramos del mismo día deben
    contar como un único día trabajado.
    """

    resumen = calcular_resumen_empleados(
        jornadas_ejemplo()
    )

    empleado = resumen[0]

    assert empleado["empleado_id"] == 1
    assert empleado["dias_trabajados"] == 2
    assert empleado["numero_tramos"] == 3


def test_resumen_empleado_calcula_tiempo_total():
    """
    El tiempo de todos los tramos
    debe sumarse correctamente.
    """

    resumen = calcular_resumen_empleados(
        jornadas_ejemplo()
    )

    empleado = resumen[0]

    assert (
        empleado["segundos_totales"]
        == 50400
    )

    assert (
        empleado["tiempo_total"]
        == "14 h 0 min"
    )

    assert (
        empleado["media_diaria"]
        == "7 h 0 min"
    )


def test_resumen_empleado_separa_modalidades():
    """
    El informe debe diferenciar tiempo
    presencial y teletrabajo.
    """

    resumen = calcular_resumen_empleados(
        jornadas_ejemplo()
    )

    empleado = resumen[0]

    assert (
        empleado["tiempo_presencial"]
        == "12 h 0 min"
    )

    assert (
        empleado["tiempo_teletrabajo"]
        == "2 h 0 min"
    )


def test_resumen_empleados_vacio():
    """
    Sin jornadas no debe existir
    ningún resumen de empleados.
    """

    assert calcular_resumen_empleados(
        []
    ) == []


# ==================================================
# RESUMEN GENERAL
# ==================================================

def test_resumen_general():
    """
    Comprueba las estadísticas generales
    de un conjunto de jornadas.
    """

    resumen = calcular_resumen_general(
        jornadas_ejemplo()
    )

    assert resumen["dias_trabajados"] == 3
    assert resumen["numero_tramos"] == 4

    assert (
        resumen["tiempo_total"]
        == "19 h 0 min"
    )

    assert (
        resumen["tiempo_presencial"]
        == "12 h 0 min"
    )

    assert (
        resumen["tiempo_teletrabajo"]
        == "7 h 0 min"
    )


def test_resumen_general_media_diaria():
    """
    La media general utiliza las parejas
    empleado/día como días trabajados.
    """

    resumen = calcular_resumen_general(
        jornadas_ejemplo()
    )

    assert (
        resumen["media_diaria"]
        == "6 h 20 min"
    )


def test_resumen_general_vacio():
    """
    Un informe sin jornadas debe
    devolver estadísticas a cero.
    """

    resumen = calcular_resumen_general(
        []
    )

    assert resumen["dias_trabajados"] == 0
    assert resumen["numero_tramos"] == 0
    assert resumen["tiempo_total"] == "0 h 0 min"
    assert resumen["media_diaria"] == "0 h 0 min"
    assert resumen["tiempo_presencial"] == "0 h 0 min"
    assert resumen["tiempo_teletrabajo"] == "0 h 0 min"


# ==================================================
# PROTECCIÓN DE RUTAS
# ==================================================

def test_informes_requiere_autenticacion(
    client,
):
    """
    El panel de informes debe estar
    protegido por autenticación.
    """

    respuesta = client.get(
        "/admin/informes",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_csv_requiere_autenticacion(client):
    """
    La exportación CSV también
    debe estar protegida.
    """

    respuesta = client.get(
        "/admin/informes/csv",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302


def test_excel_requiere_autenticacion(client):
    """
    La exportación Excel también
    debe estar protegida.
    """

    respuesta = client.get(
        "/admin/informes/excel",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302


def test_pdf_requiere_autenticacion(client):
    """
    La exportación PDF también
    debe estar protegida.
    """

    respuesta = client.get(
        "/admin/informes/pdf",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302


# ==================================================
# PANEL HTML
# ==================================================

def test_informes_accesible_con_admin(
    client,
):
    """
    Un administrador autenticado debe
    poder acceder al panel.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes"
    )

    assert respuesta.status_code == 200


def test_informe_muestra_jornada(
    client,
    db_path,
):
    """
    Una jornada completa debe aparecer
    en el informe HTML.
    """

    insertar_jornada_completa(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes"
    )

    contenido = respuesta.get_data(
        as_text=True
    )

    assert respuesta.status_code == 200
    assert "Empleado Test" in contenido
    assert "4 h 30 min" in contenido


# ==================================================
# CSV
# ==================================================

def test_exporta_csv_correctamente(
    client,
    db_path,
):
    """
    El CSV debe descargarse y contener
    la jornada registrada.
    """

    insertar_jornada_completa(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/csv"
    )

    assert respuesta.status_code == 200

    assert (
        "text/csv"
        in respuesta.content_type
    )

    assert (
        "informe_jornadas.csv"
        in respuesta.headers[
            "Content-Disposition"
        ]
    )

    contenido = respuesta.data.decode(
        "utf-8-sig"
    )

    assert "Empleado;Fecha;Entrada;Salida" in contenido
    assert "Empleado Test" in contenido
    assert "09/10/2026" in contenido
    assert "Presencial" in contenido
    assert "4 h 30 min" in contenido


def test_csv_respeta_filtro_modalidad(
    client,
    db_path,
):
    """
    Los filtros GET deben aplicarse
    también a las exportaciones.
    """

    insertar_jornada_completa(
        db_path,
        modalidad="presencial",
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/csv"
        "?modalidad=teletrabajo"
    )

    contenido = respuesta.data.decode(
        "utf-8-sig"
    )

    assert "Empleado Test" not in contenido


# ==================================================
# EXCEL
# ==================================================

def test_exporta_excel_correctamente(
    client,
    db_path,
):
    """
    La exportación debe generar
    un archivo XLSX válido.
    """

    insertar_jornada_completa(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/excel"
    )

    assert respuesta.status_code == 200

    assert (
        "informe_jornadas.xlsx"
        in respuesta.headers[
            "Content-Disposition"
        ]
    )

    libro = load_workbook(
        BytesIO(respuesta.data)
    )

    hoja = libro[
        "Informe de jornadas"
    ]

    assert (
        hoja["A1"].value
        == "Informe de jornadas laborales"
    )

    assert hoja["A8"].value == "Empleado"
    assert hoja["B8"].value == "Fecha"
    assert hoja["F8"].value == "Tiempo trabajado"

    assert hoja["A9"].value == "Empleado Test"
    assert hoja["B9"].value == "09/10/2026"
    assert hoja["E9"].value == "Presencial"
    assert hoja["F9"].value == "4 h 30 min"


def test_excel_contiene_resumen(
    client,
    db_path,
):
    """
    El Excel debe incluir también
    las estadísticas generales.
    """

    insertar_jornada_completa(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/excel"
    )

    libro = load_workbook(
        BytesIO(respuesta.data)
    )

    hoja = libro[
        "Informe de jornadas"
    ]

    assert hoja["A3"].value == "Días trabajados"
    assert hoja["B3"].value == 1

    assert hoja["A4"].value == "Tiempo total"
    assert hoja["B4"].value == "4 h 30 min"

    assert hoja["D3"].value == "Tramos"
    assert hoja["E3"].value == 1


# ==================================================
# PDF
# ==================================================

def test_exporta_pdf_correctamente(
    client,
    db_path,
):
    """
    La exportación debe generar
    un documento PDF válido.
    """

    insertar_jornada_completa(
        db_path
    )

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/pdf"
    )

    assert respuesta.status_code == 200

    assert (
        respuesta.content_type
        == "application/pdf"
    )

    assert (
        "informe_jornadas.pdf"
        in respuesta.headers[
            "Content-Disposition"
        ]
    )

    # Todo PDF válido comienza con esta firma.
    assert respuesta.data.startswith(
        b"%PDF"
    )

    # Debe contener una cantidad razonable
    # de datos y no ser un archivo vacío.
    assert len(respuesta.data) > 1000


def test_pdf_sin_datos_sigue_siendo_valido(
    client,
):
    """
    Incluso sin jornadas, la exportación
    PDF debe seguir generándose.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/informes/pdf"
    )

    assert respuesta.status_code == 200

    assert respuesta.data.startswith(
        b"%PDF"
    )

    assert len(respuesta.data) > 1000