from datetime import datetime


def calcular_jornadas(fichajes, descansos=None):
    """Empareja cada entrada con su salida y calcula cada tramo trabajado."""
    jornadas = []
    entradas_pendientes = {}

    for fichaje in fichajes:
        fichaje_id = fichaje[0]
        empleado_id = fichaje[1]
        nombre = fichaje[2]
        tipo = fichaje[3]
        fecha = fichaje[4]
        hora = fichaje[5]
        fecha_hora = fichaje[6]
        modalidad = fichaje[7]

        if tipo == "entrada":
            entradas_pendientes[empleado_id] = {
                "id": fichaje_id,
                "nombre": nombre,
                "fecha": fecha,
                "hora": hora,
                "fecha_hora": fecha_hora,
                "modalidad": modalidad,
            }

        elif tipo == "salida" and empleado_id in entradas_pendientes:
            entrada = entradas_pendientes[empleado_id]

            fecha_entrada = datetime.strptime(
                entrada["fecha_hora"],
                "%Y-%m-%d %H:%M:%S"
            )
            fecha_salida = datetime.strptime(
                fecha_hora,
                "%Y-%m-%d %H:%M:%S"
            )

            duracion = fecha_salida - fecha_entrada
            segundos_totales = int(duracion.total_seconds())
            presencia = max(0, segundos_totales)
            pausa = descuento = 0
            for inicio, fin, pago in (descansos or {}).get(entrada["id"], []):
                a = max(fecha_entrada, datetime.fromisoformat(inicio))
                b = min(fecha_salida, datetime.fromisoformat(fin) if fin else fecha_salida)
                segundos = max(0, int((b-a).total_seconds()))
                pausa += segundos
                if not pago:
                    descuento += segundos
            segundos_totales = max(0, presencia - descuento)
            horas = segundos_totales // 3600
            minutos = (segundos_totales % 3600) // 60

            jornadas.append({
                "empleado_id": empleado_id,
                "nombre": nombre,
                "fecha": entrada["fecha"],
                "fecha_iso": fecha_entrada.strftime("%Y-%m-%d"),
                "entrada": entrada["hora"],
                "salida": hora,
                "cierre_automatico": len(fichaje)>8 and fichaje[8]=="cierre_automatico",
                "modalidad": entrada["modalidad"],
                "presencia_segundos": presencia,
                "descanso_segundos": pausa,
                "horas": horas,
                "minutos": minutos,
                "segundos_totales": segundos_totales,
                "duracion_texto": f"{horas} h {minutos} min",
            })

            del entradas_pendientes[empleado_id]

    return jornadas


def calcular_totales_diarios(jornadas):
    """Agrupa los tramos por empleado y fecha."""
    totales = {}

    for jornada in jornadas:
        clave = (jornada["empleado_id"], jornada["fecha"])

        if clave not in totales:
            totales[clave] = {
                "empleado_id": jornada["empleado_id"],
                "nombre": jornada["nombre"],
                "fecha": jornada["fecha"],
                "segundos_totales": 0,
                "numero_tramos": 0,
            }

        totales[clave]["segundos_totales"] += jornada["segundos_totales"]
        totales[clave]["numero_tramos"] += 1

    resultados = []

    for total in totales.values():
        segundos = total["segundos_totales"]
        horas = segundos // 3600
        minutos = (segundos % 3600) // 60

        total["horas"] = horas
        total["minutos"] = minutos
        total["duracion_texto"] = f"{horas} h {minutos} min"
        resultados.append(total)

    return resultados


def calcular_resumen_periodo(jornadas, totales_diarios):
    """Calcula estadísticas del conjunto de jornadas mostrado."""
    dias_trabajados = len(totales_diarios)
    numero_tramos = len(jornadas)
    segundos_totales = sum(
        jornada["segundos_totales"]
        for jornada in jornadas
    )

    horas_totales = segundos_totales // 3600
    minutos_totales = (segundos_totales % 3600) // 60

    segundos_media = (
        segundos_totales // dias_trabajados
        if dias_trabajados > 0
        else 0
    )

    horas_media = segundos_media // 3600
    minutos_media = (segundos_media % 3600) // 60

    return {
        "dias_trabajados": dias_trabajados,
        "numero_tramos": numero_tramos,
        "segundos_totales": segundos_totales,
        "tiempo_total": f"{horas_totales} h {minutos_totales} min",
        "media_diaria": f"{horas_media} h {minutos_media} min",
    }


def filtrar_jornadas(
    jornadas,
    empleado_filtro="",
    modalidad_filtro="",
    fecha_desde="",
    fecha_hasta="",
):
    """Aplica los filtros del panel de jornadas."""
    resultado = []

    for jornada in jornadas:
        if empleado_filtro and str(jornada["empleado_id"]) != empleado_filtro:
            continue

        if modalidad_filtro and jornada["modalidad"] != modalidad_filtro:
            continue

        if fecha_desde and jornada["fecha_iso"] < fecha_desde:
            continue

        if fecha_hasta and jornada["fecha_iso"] > fecha_hasta:
            continue

        resultado.append(jornada)

    return resultado
