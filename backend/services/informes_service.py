def formatear_duracion(segundos):
    """Convierte segundos en horas y minutos."""
    segundos = max(0, int(segundos))

    horas = segundos // 3600
    minutos = (segundos % 3600) // 60

    return f"{horas} h {minutos} min"


def calcular_resumen_empleados(jornadas):
    """Calcula las estadísticas de cada empleado."""
    resumen = {}

    for jornada in jornadas:
        empleado_id = jornada["empleado_id"]

        if empleado_id not in resumen:
            resumen[empleado_id] = {
                "empleado_id": empleado_id,
                "nombre": jornada["nombre"],
                "segundos_totales": 0,
                "segundos_presencial": 0,
                "segundos_teletrabajo": 0,
                "dias": set(),
                "numero_tramos": 0,
            }

        empleado = resumen[empleado_id]
        segundos = jornada["segundos_totales"]

        empleado["segundos_totales"] += segundos
        empleado["dias"].add(jornada["fecha_iso"])
        empleado["numero_tramos"] += 1

        if jornada["modalidad"] == "presencial":
            empleado["segundos_presencial"] += segundos

        elif jornada["modalidad"] == "teletrabajo":
            empleado["segundos_teletrabajo"] += segundos

    resultados = []

    for empleado in resumen.values():
        dias_trabajados = len(empleado["dias"])
        segundos_totales = empleado["segundos_totales"]

        segundos_media = (
            segundos_totales // dias_trabajados
            if dias_trabajados > 0
            else 0
        )

        resultados.append({
            "empleado_id": empleado["empleado_id"],
            "nombre": empleado["nombre"],
            "dias_trabajados": dias_trabajados,
            "numero_tramos": empleado["numero_tramos"],
            "segundos_totales": segundos_totales,
            "tiempo_total": formatear_duracion(segundos_totales),
            "media_diaria": formatear_duracion(segundos_media),
            "tiempo_presencial": formatear_duracion(
                empleado["segundos_presencial"]
            ),
            "tiempo_teletrabajo": formatear_duracion(
                empleado["segundos_teletrabajo"]
            ),
        })

    return resultados


def calcular_resumen_general(jornadas):
    """Calcula las estadísticas generales del informe."""
    segundos_totales = 0
    segundos_presencial = 0
    segundos_teletrabajo = 0
    dias = set()

    for jornada in jornadas:
        segundos = jornada["segundos_totales"]

        segundos_totales += segundos

        dias.add((
            jornada["empleado_id"],
            jornada["fecha_iso"],
        ))

        if jornada["modalidad"] == "presencial":
            segundos_presencial += segundos

        elif jornada["modalidad"] == "teletrabajo":
            segundos_teletrabajo += segundos

    dias_trabajados = len(dias)

    segundos_media = (
        segundos_totales // dias_trabajados
        if dias_trabajados > 0
        else 0
    )

    return {
        "dias_trabajados": dias_trabajados,
        "numero_tramos": len(jornadas),
        "tiempo_total": formatear_duracion(segundos_totales),
        "media_diaria": formatear_duracion(segundos_media),
        "tiempo_presencial": formatear_duracion(segundos_presencial),
        "tiempo_teletrabajo": formatear_duracion(
            segundos_teletrabajo
        ),
    }