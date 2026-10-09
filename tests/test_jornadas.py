from backend.services.jornadas_service import (
    calcular_jornadas,
    calcular_resumen_periodo,
    calcular_totales_diarios,
    filtrar_jornadas,
)


# ==================================================
# DATOS AUXILIARES
# ==================================================

def crear_fichaje(
    fichaje_id,
    empleado_id,
    nombre,
    tipo,
    fecha,
    hora,
    fecha_hora,
    modalidad,
):
    """
    Crea una tupla con la misma estructura
    que devuelve la consulta SQL de jornadas.
    """

    return (
        fichaje_id,
        empleado_id,
        nombre,
        tipo,
        fecha,
        hora,
        fecha_hora,
        modalidad,
    )


# ==================================================
# CALCULAR JORNADAS
# ==================================================

def test_calcula_jornada_simple():
    """
    Una entrada y una salida deben formar
    una jornada con la duración correcta.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Test",
            "entrada",
            "09/10/2026",
            "08:00:00",
            "2026-10-09 08:00:00",
            "presencial",
        ),
        crear_fichaje(
            2,
            1,
            "Empleado Test",
            "salida",
            "09/10/2026",
            "12:30:00",
            "2026-10-09 12:30:00",
            "presencial",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert len(jornadas) == 1

    jornada = jornadas[0]

    assert jornada["empleado_id"] == 1
    assert jornada["nombre"] == "Empleado Test"
    assert jornada["fecha"] == "09/10/2026"
    assert jornada["fecha_iso"] == "2026-10-09"
    assert jornada["entrada"] == "08:00:00"
    assert jornada["salida"] == "12:30:00"
    assert jornada["modalidad"] == "presencial"

    assert jornada["horas"] == 4
    assert jornada["minutos"] == 30
    assert jornada["segundos_totales"] == 16200
    assert jornada["duracion_texto"] == "4 h 30 min"


def test_entrada_sin_salida_no_genera_jornada():
    """
    Una entrada todavía abierta no debe
    considerarse una jornada terminada.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Test",
            "entrada",
            "09/10/2026",
            "08:00:00",
            "2026-10-09 08:00:00",
            "presencial",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert jornadas == []


def test_salida_sin_entrada_no_genera_jornada():
    """
    Una salida aislada no debe generar
    una jornada inexistente.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Test",
            "salida",
            "09/10/2026",
            "12:00:00",
            "2026-10-09 12:00:00",
            "presencial",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert jornadas == []


def test_calcula_varios_tramos_mismo_dia():
    """
    Un empleado puede tener varios tramos
    de trabajo durante el mismo día.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Test",
            "entrada",
            "09/10/2026",
            "08:00:00",
            "2026-10-09 08:00:00",
            "presencial",
        ),
        crear_fichaje(
            2,
            1,
            "Empleado Test",
            "salida",
            "09/10/2026",
            "12:00:00",
            "2026-10-09 12:00:00",
            "presencial",
        ),
        crear_fichaje(
            3,
            1,
            "Empleado Test",
            "entrada",
            "09/10/2026",
            "13:00:00",
            "2026-10-09 13:00:00",
            "presencial",
        ),
        crear_fichaje(
            4,
            1,
            "Empleado Test",
            "salida",
            "09/10/2026",
            "17:30:00",
            "2026-10-09 17:30:00",
            "presencial",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert len(jornadas) == 2

    assert (
        jornadas[0]["duracion_texto"]
        == "4 h 0 min"
    )

    assert (
        jornadas[1]["duracion_texto"]
        == "4 h 30 min"
    )


def test_calcula_empleados_independientemente():
    """
    Las entradas pendientes deben mantenerse
    separadas para cada empleado.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Uno",
            "entrada",
            "09/10/2026",
            "08:00:00",
            "2026-10-09 08:00:00",
            "presencial",
        ),
        crear_fichaje(
            2,
            2,
            "Empleado Dos",
            "entrada",
            "09/10/2026",
            "09:00:00",
            "2026-10-09 09:00:00",
            "teletrabajo",
        ),
        crear_fichaje(
            3,
            1,
            "Empleado Uno",
            "salida",
            "09/10/2026",
            "12:00:00",
            "2026-10-09 12:00:00",
            "presencial",
        ),
        crear_fichaje(
            4,
            2,
            "Empleado Dos",
            "salida",
            "09/10/2026",
            "14:00:00",
            "2026-10-09 14:00:00",
            "teletrabajo",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert len(jornadas) == 2

    assert jornadas[0]["nombre"] == "Empleado Uno"
    assert jornadas[0]["duracion_texto"] == "4 h 0 min"

    assert jornadas[1]["nombre"] == "Empleado Dos"
    assert jornadas[1]["duracion_texto"] == "5 h 0 min"


def test_jornada_conserva_modalidad_de_entrada():
    """
    La modalidad de una jornada procede
    del fichaje de entrada.
    """

    fichajes = [
        crear_fichaje(
            1,
            1,
            "Empleado Test",
            "entrada",
            "09/10/2026",
            "08:00:00",
            "2026-10-09 08:00:00",
            "teletrabajo",
        ),
        crear_fichaje(
            2,
            1,
            "Empleado Test",
            "salida",
            "09/10/2026",
            "10:00:00",
            "2026-10-09 10:00:00",
            "presencial",
        ),
    ]

    jornadas = calcular_jornadas(
        fichajes
    )

    assert jornadas[0]["modalidad"] == "teletrabajo"


# ==================================================
# TOTALES DIARIOS
# ==================================================

def test_calcula_total_diario_varios_tramos():
    """
    Dos tramos del mismo empleado y día
    deben sumarse en un único total diario.
    """

    jornadas = [
        {
            "empleado_id": 1,
            "nombre": "Empleado Test",
            "fecha": "09/10/2026",
            "segundos_totales": 14400,
        },
        {
            "empleado_id": 1,
            "nombre": "Empleado Test",
            "fecha": "09/10/2026",
            "segundos_totales": 16200,
        },
    ]

    totales = calcular_totales_diarios(
        jornadas
    )

    assert len(totales) == 1

    total = totales[0]

    assert total["numero_tramos"] == 2
    assert total["segundos_totales"] == 30600
    assert total["horas"] == 8
    assert total["minutos"] == 30
    assert total["duracion_texto"] == "8 h 30 min"


def test_totales_separan_dias_distintos():
    """
    Las jornadas de fechas diferentes
    deben generar totales independientes.
    """

    jornadas = [
        {
            "empleado_id": 1,
            "nombre": "Empleado Test",
            "fecha": "08/10/2026",
            "segundos_totales": 28800,
        },
        {
            "empleado_id": 1,
            "nombre": "Empleado Test",
            "fecha": "09/10/2026",
            "segundos_totales": 25200,
        },
    ]

    totales = calcular_totales_diarios(
        jornadas
    )

    assert len(totales) == 2


def test_totales_separan_empleados():
    """
    Dos empleados deben tener sus propios
    totales aunque trabajen el mismo día.
    """

    jornadas = [
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha": "09/10/2026",
            "segundos_totales": 28800,
        },
        {
            "empleado_id": 2,
            "nombre": "Empleado Dos",
            "fecha": "09/10/2026",
            "segundos_totales": 25200,
        },
    ]

    totales = calcular_totales_diarios(
        jornadas
    )

    assert len(totales) == 2


# ==================================================
# RESUMEN DEL PERIODO
# ==================================================

def test_calcula_resumen_periodo():
    """
    El resumen debe calcular días, tramos,
    tiempo total y media diaria.
    """

    jornadas = [
        {
            "segundos_totales": 28800,
        },
        {
            "segundos_totales": 25200,
        },
    ]

    totales_diarios = [
        {"fecha": "08/10/2026"},
        {"fecha": "09/10/2026"},
    ]

    resumen = calcular_resumen_periodo(
        jornadas,
        totales_diarios,
    )

    assert resumen["dias_trabajados"] == 2
    assert resumen["numero_tramos"] == 2
    assert resumen["segundos_totales"] == 54000
    assert resumen["tiempo_total"] == "15 h 0 min"
    assert resumen["media_diaria"] == "7 h 30 min"


def test_resumen_vacio():
    """
    Un periodo sin jornadas debe devolver
    valores a cero sin provocar errores.
    """

    resumen = calcular_resumen_periodo(
        [],
        [],
    )

    assert resumen["dias_trabajados"] == 0
    assert resumen["numero_tramos"] == 0
    assert resumen["segundos_totales"] == 0
    assert resumen["tiempo_total"] == "0 h 0 min"
    assert resumen["media_diaria"] == "0 h 0 min"


# ==================================================
# FILTROS
# ==================================================

def jornadas_para_filtros():
    """
    Conjunto de jornadas ficticias para
    comprobar los filtros del panel.
    """

    return [
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha_iso": "2026-10-07",
            "modalidad": "presencial",
        },
        {
            "empleado_id": 1,
            "nombre": "Empleado Uno",
            "fecha_iso": "2026-10-08",
            "modalidad": "teletrabajo",
        },
        {
            "empleado_id": 2,
            "nombre": "Empleado Dos",
            "fecha_iso": "2026-10-09",
            "modalidad": "presencial",
        },
    ]


def test_filtra_por_empleado():
    """
    El filtro de empleado debe mostrar
    únicamente sus jornadas.
    """

    resultado = filtrar_jornadas(
        jornadas_para_filtros(),
        empleado_filtro="1",
    )

    assert len(resultado) == 2

    assert all(
        jornada["empleado_id"] == 1
        for jornada in resultado
    )


def test_filtra_por_modalidad():
    """
    El filtro de modalidad debe funcionar
    independientemente del empleado.
    """

    resultado = filtrar_jornadas(
        jornadas_para_filtros(),
        modalidad_filtro="teletrabajo",
    )

    assert len(resultado) == 1

    assert (
        resultado[0]["modalidad"]
        == "teletrabajo"
    )


def test_filtra_fecha_desde():
    """
    El límite inferior de fecha
    debe ser inclusivo.
    """

    resultado = filtrar_jornadas(
        jornadas_para_filtros(),
        fecha_desde="2026-10-08",
    )

    assert len(resultado) == 2

    assert all(
        jornada["fecha_iso"] >= "2026-10-08"
        for jornada in resultado
    )


def test_filtra_fecha_hasta():
    """
    El límite superior de fecha
    debe ser inclusivo.
    """

    resultado = filtrar_jornadas(
        jornadas_para_filtros(),
        fecha_hasta="2026-10-08",
    )

    assert len(resultado) == 2

    assert all(
        jornada["fecha_iso"] <= "2026-10-08"
        for jornada in resultado
    )


def test_combina_varios_filtros():
    """
    Los distintos filtros deben poder
    utilizarse simultáneamente.
    """

    resultado = filtrar_jornadas(
        jornadas_para_filtros(),
        empleado_filtro="1",
        modalidad_filtro="teletrabajo",
        fecha_desde="2026-10-08",
        fecha_hasta="2026-10-09",
    )

    assert len(resultado) == 1

    assert resultado[0]["empleado_id"] == 1
    assert resultado[0]["modalidad"] == "teletrabajo"
    assert resultado[0]["fecha_iso"] == "2026-10-08"


# ==================================================
# RUTA WEB
# ==================================================

def test_jornadas_requiere_autenticacion(
    client,
):
    """
    El panel de jornadas no debe ser
    accesible sin sesión de administrador.
    """

    respuesta = client.get(
        "/admin/jornadas",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_jornadas_accesible_con_admin(
    client,
):
    """
    Un administrador autenticado debe poder
    acceder al panel de jornadas.
    """

    from conftest import (
        ADMIN_TEST_PASSWORD,
        ADMIN_TEST_USUARIO,
    )

    client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
    )

    respuesta = client.get(
        "/admin/jornadas"
    )

    assert respuesta.status_code == 200