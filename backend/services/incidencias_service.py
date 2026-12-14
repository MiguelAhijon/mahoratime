from datetime import datetime

from backend.database import conectar_db


def obtener_jornadas_abiertas(empresa_id):
    """
    Obtiene los empleados de una empresa cuyo último
    fichaje es una entrada.

    Si el último fichaje de un empleado es una entrada,
    significa que actualmente tiene una jornada abierta.
    """

    conexion = conectar_db()

    resultados = conexion.execute("""
        SELECT
            e.id,
            e.nombre,
            f.id,
            f.fecha,
            f.hora,
            f.fecha_hora,
            f.modalidad
        FROM empleados e
        JOIN fichajes f
            ON f.id = (
                SELECT f2.id
                FROM fichajes f2
                WHERE f2.empleado_id = e.id
                ORDER BY f2.id DESC
                LIMIT 1
            )
        WHERE f.tipo = 'entrada'
          AND f.fecha_hora IS NOT NULL
          AND e.empresa_id = ?
        ORDER BY f.fecha_hora ASC
    """, (
        empresa_id,
    )).fetchall()

    conexion.close()

    incidencias = []
    ahora = datetime.now()

    for resultado in resultados:

        fecha_entrada = datetime.strptime(
            resultado[5],
            "%Y-%m-%d %H:%M:%S"
        )

        segundos = max(
            0,
            int(
                (ahora - fecha_entrada).total_seconds()
            )
        )

        horas = segundos // 3600
        minutos = (segundos % 3600) // 60

        incidencias.append({
            "empleado_id": resultado[0],
            "nombre": resultado[1],
            "fichaje_id": resultado[2],
            "fecha": resultado[3],
            "hora": resultado[4],
            "fecha_hora": resultado[5],
            "modalidad": resultado[6],
            "tiempo_abierto": f"{horas} h {minutos} min",
        })

    return incidencias


def obtener_historial_correcciones(empresa_id):
    """
    Devuelve las correcciones administrativas
    registradas para una empresa.
    """

    conexion = conectar_db()

    correcciones = conexion.execute("""
        SELECT
            c.id,
            e.nombre,
            c.accion,
            c.motivo,
            c.fecha_correccion,
            f.fecha,
            f.hora
        FROM correcciones c
        JOIN fichajes f
            ON c.fichaje_id = f.id
        JOIN empleados e
            ON f.empleado_id = e.id
        WHERE e.empresa_id = ?
        ORDER BY c.id DESC
    """, (
        empresa_id,
    )).fetchall()

    conexion.close()

    return correcciones


def cerrar_jornada_manualmente(
    fichaje_id,
    administrador_id,
    empresa_id,
    fecha_salida,
    hora_salida,
    motivo
):
    """
    Registra una salida administrativa para una jornada
    abierta perteneciente a la empresa del administrador
    y guarda la operación en la auditoría.

    Devuelve:
        (True, mensaje) si se realiza correctamente.
        (False, mensaje) si existe algún problema.
    """

    motivo = motivo.strip()
    fecha_salida = fecha_salida.strip()
    hora_salida = hora_salida.strip()

    # ---------------------------------------------
    # VALIDACIONES DEL FORMULARIO
    # ---------------------------------------------

    if not fecha_salida or not hora_salida:
        return (
            False,
            "Debes indicar la fecha y la hora de salida."
        )

    if not motivo:
        return (
            False,
            "Debes indicar el motivo de la corrección."
        )

    if len(motivo) < 10:
        return (
            False,
            "El motivo debe ser más descriptivo."
        )

    try:
        salida_datetime = datetime.strptime(
            f"{fecha_salida} {hora_salida}",
            "%Y-%m-%d %H:%M"
        )

    except ValueError:
        return (
            False,
            "La fecha u hora introducida no es válida."
        )

    # ---------------------------------------------
    # OBTENEMOS LA ENTRADA
    # ---------------------------------------------
    # Además comprobamos que el empleado pertenece
    # a la empresa del administrador.

    conexion = conectar_db()

    conexion.execute("BEGIN IMMEDIATE")
    entrada = conexion.execute("""
        SELECT
            f.id,
            f.empleado_id,
            f.fecha_hora,
            f.modalidad
        FROM fichajes f
        JOIN empleados e
            ON f.empleado_id = e.id
        WHERE f.id = ?
          AND f.tipo = 'entrada'
          AND e.empresa_id = ?
    """, (
        fichaje_id,
        empresa_id,
    )).fetchone()

    if not entrada:
        conexion.close()

        return (
            False,
            "La entrada indicada no existe "
            "o no pertenece a tu empresa."
        )

    # ---------------------------------------------
    # COMPROBAMOS QUE SIGUE SIENDO LA ÚLTIMA ACCIÓN
    # ---------------------------------------------

    ultimo_fichaje = conexion.execute("""
        SELECT
            f.id,
            f.tipo
        FROM fichajes f
        JOIN empleados e
            ON f.empleado_id = e.id
        WHERE f.empleado_id = ?
          AND e.empresa_id = ?
        ORDER BY f.id DESC
        LIMIT 1
    """, (
        entrada[1],
        empresa_id,
    )).fetchone()

    if (
        not ultimo_fichaje
        or ultimo_fichaje[0] != fichaje_id
        or ultimo_fichaje[1] != "entrada"
    ):
        conexion.close()

        return (
            False,
            "Esta jornada ya no está abierta."
        )

    entrada_datetime = datetime.strptime(
        entrada[2],
        "%Y-%m-%d %H:%M:%S"
    )

    # ---------------------------------------------
    # VALIDACIONES TEMPORALES
    # ---------------------------------------------

    if salida_datetime <= entrada_datetime:
        conexion.close()

        return (
            False,
            "La salida debe ser posterior a la entrada."
        )

    ahora = datetime.now()

    if salida_datetime > ahora:
        conexion.close()

        return (
            False,
            "No puedes registrar una salida en el futuro."
        )

    duracion = salida_datetime - entrada_datetime

    if duracion.total_seconds() > 24 * 60 * 60:
        conexion.close()

        return (
            False,
            "La jornada corregida no puede superar las 24 horas."
        )

    # ---------------------------------------------
    # CREAMOS LA SALIDA ADMINISTRATIVA
    # ---------------------------------------------

    fecha = salida_datetime.strftime(
        "%d/%m/%Y"
    )

    hora = salida_datetime.strftime(
        "%H:%M:%S"
    )

    fecha_hora = salida_datetime.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    try:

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
            VALUES (?, 'salida', ?, ?, NULL, ?, ?)
        """, (
            entrada[1],
            fecha,
            hora,
            fecha_hora,
            entrada[3],
        ))

        salida_id = cursor.lastrowid

        # -----------------------------------------
        # REGISTRAMOS LA AUDITORÍA
        # -----------------------------------------

        fecha_correccion = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        conexion.execute("""
            INSERT INTO correcciones (
                fichaje_id,
                administrador_id,
                accion,
                motivo,
                fecha_correccion
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            salida_id,
            administrador_id,
            "Salida añadida manualmente",
            motivo,
            fecha_correccion,
        ))

        conexion.commit()

    except Exception:
        conexion.rollback()
        conexion.close()
        raise

    conexion.close()

    return (
        True,
        "Salida manual registrada correctamente. "
        "La corrección ha quedado guardada "
        "en el historial de auditoría."
    )