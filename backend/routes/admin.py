from datetime import datetime, timedelta

from flask import Blueprint, redirect, render_template, request, session

from backend.database import conectar_db
from backend.services.jornadas_service import calcular_jornadas


admin_bp = Blueprint("admin", __name__)


def requiere_admin():
    """Comprueba que exista una sesión de administrador activa."""
    return "admin_id" in session


def formatear_duracion(segundos):
    """Convierte segundos a un texto legible de horas y minutos."""
    segundos = max(0, int(segundos))

    horas = segundos // 3600
    minutos = (segundos % 3600) // 60

    return f"{horas} h {minutos} min"


@admin_bp.route("/admin")
def panel_admin():
    """Dashboard principal del área de administración."""
    if not requiere_admin():
        return redirect("/admin/login")

    conexion = conectar_db()

    ahora = datetime.now()
    hoy_iso = ahora.strftime("%Y-%m-%d")

    # =====================================================
    # PERIODO DE LA GRÁFICA
    # =====================================================

    periodos_permitidos = {7, 14, 30}

    try:
        periodo_dias = int(request.args.get("periodo", 7))
    except (TypeError, ValueError):
        periodo_dias = 7

    if periodo_dias not in periodos_permitidos:
        periodo_dias = 7

    fecha_inicio = (
        ahora.date()
        - timedelta(days=periodo_dias - 1)
    )

    fecha_inicio_iso = fecha_inicio.strftime("%Y-%m-%d")

    # =====================================================
    # EMPLEADOS
    # =====================================================

    total_empleados = conexion.execute("""
        SELECT COUNT(*)
        FROM empleados
    """).fetchone()[0]

    empleados_activos = conexion.execute("""
        SELECT COUNT(*)
        FROM empleados
        WHERE activo = 1
    """).fetchone()[0]

    # =====================================================
    # FICHAJES DE HOY
    #
    # IMPORTANTE:
    # fecha_hora -> YYYY-MM-DD HH:MM:SS
    # fecha      -> DD/MM/YYYY
    #
    # Para cálculos utilizamos fecha_hora.
    # =====================================================

    fichajes_hoy = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes
        WHERE fecha_hora IS NOT NULL
          AND substr(fecha_hora, 1, 10) = ?
    """, (hoy_iso,)).fetchone()[0]

    entradas_hoy = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes
        WHERE fecha_hora IS NOT NULL
          AND substr(fecha_hora, 1, 10) = ?
          AND tipo = 'entrada'
    """, (hoy_iso,)).fetchone()[0]

    salidas_hoy = conexion.execute("""
        SELECT COUNT(*)
        FROM fichajes
        WHERE fecha_hora IS NOT NULL
          AND substr(fecha_hora, 1, 10) = ?
          AND tipo = 'salida'
    """, (hoy_iso,)).fetchone()[0]

    # =====================================================
    # EMPLEADOS TRABAJANDO AHORA
    # =====================================================

    empleados_trabajando = conexion.execute("""
        SELECT
            e.id,
            e.nombre,
            f.hora,
            f.modalidad,
            f.fecha_hora
        FROM empleados e
        JOIN fichajes f
            ON f.id = (
                SELECT f2.id
                FROM fichajes f2
                WHERE f2.empleado_id = e.id
                ORDER BY f2.id DESC
                LIMIT 1
            )
        WHERE e.activo = 1
          AND f.tipo = 'entrada'
        ORDER BY f.fecha_hora ASC
    """).fetchall()

    trabajadores_actuales = len(
        empleados_trabajando
    )

    # =====================================================
    # FICHAJES PARA CÁLCULO DE JORNADAS
    # =====================================================

    fichajes_calculo = conexion.execute("""
        SELECT
            f.id,
            f.empleado_id,
            e.nombre,
            f.tipo,
            f.fecha,
            f.hora,
            f.fecha_hora,
            f.modalidad
        FROM fichajes f
        JOIN empleados e
            ON f.empleado_id = e.id
        WHERE f.fecha_hora IS NOT NULL
        ORDER BY f.id ASC
    """).fetchall()

    jornadas = calcular_jornadas(
        fichajes_calculo
    )

    # =====================================================
    # TIEMPO COMPLETADO HOY
    # =====================================================

    jornadas_hoy = [
        jornada
        for jornada in jornadas
        if jornada["fecha_iso"] == hoy_iso
    ]

    segundos_hoy = sum(
        jornada["segundos_totales"]
        for jornada in jornadas_hoy
    )

    tiempo_trabajado_hoy = (
        formatear_duracion(segundos_hoy)
    )

    # =====================================================
    # TIEMPO DE JORNADAS ABIERTAS HOY
    # =====================================================

    segundos_abiertos = 0

    for empleado in empleados_trabajando:

        fecha_hora_entrada = empleado[4]

        if not fecha_hora_entrada:
            continue

        try:
            entrada_dt = datetime.strptime(
                fecha_hora_entrada,
                "%Y-%m-%d %H:%M:%S"
            )

            if entrada_dt.date() == ahora.date():

                diferencia = ahora - entrada_dt

                if diferencia.total_seconds() > 0:
                    segundos_abiertos += int(
                        diferencia.total_seconds()
                    )

        except (ValueError, TypeError):
            continue

    segundos_hoy_con_abiertos = (
        segundos_hoy
        + segundos_abiertos
    )

    tiempo_hoy_actual = formatear_duracion(
        segundos_hoy_con_abiertos
    )

    # =====================================================
    # INCIDENCIAS / JORNADAS ABIERTAS
    # =====================================================

    incidencias_abiertas = (
        trabajadores_actuales
    )

    # =====================================================
    # ACTIVIDAD DEL PERIODO
    # =====================================================

    nombres_dias = {
        0: "Lun",
        1: "Mar",
        2: "Mié",
        3: "Jue",
        4: "Vie",
        5: "Sáb",
        6: "Dom",
    }

    # Obtenemos todos los movimientos del periodo
    # agrupados por fecha.

    filas_actividad = conexion.execute("""
        SELECT
            substr(fecha_hora, 1, 10)
                AS fecha_iso,

            SUM(
                CASE
                    WHEN tipo = 'entrada'
                    THEN 1
                    ELSE 0
                END
            ) AS entradas,

            SUM(
                CASE
                    WHEN tipo = 'salida'
                    THEN 1
                    ELSE 0
                END
            ) AS salidas

        FROM fichajes

        WHERE fecha_hora IS NOT NULL

          AND substr(
                fecha_hora,
                1,
                10
              ) BETWEEN ? AND ?

        GROUP BY
            substr(fecha_hora, 1, 10)

        ORDER BY
            fecha_iso ASC
    """, (
        fecha_inicio_iso,
        hoy_iso
    )).fetchall()

    actividad_por_fecha = {
        fila[0]: {
            "entradas": fila[1] or 0,
            "salidas": fila[2] or 0,
        }
        for fila in filas_actividad
    }

    actividad_periodo = []

    max_valor_barra = 1

    for desplazamiento in range(
        periodo_dias
    ):

        fecha_dia = (
            fecha_inicio
            + timedelta(
                days=desplazamiento
            )
        )

        fecha_iso = (
            fecha_dia.strftime(
                "%Y-%m-%d"
            )
        )

        datos = actividad_por_fecha.get(
            fecha_iso,
            {
                "entradas": 0,
                "salidas": 0,
            }
        )

        entradas = datos["entradas"]
        salidas = datos["salidas"]

        max_valor_barra = max(
            max_valor_barra,
            entradas,
            salidas
        )

        actividad_periodo.append({
            "fecha": fecha_iso,

            # Fecha completa para el nuevo tooltip.
            "fecha_completa":
                fecha_dia.strftime(
                    "%d/%m/%Y"
                ),

            "fecha_corta":
                fecha_dia.strftime(
                    "%d/%m"
                ),

            "dia":
                nombres_dias[
                    fecha_dia.weekday()
                ],

            "entradas": entradas,
            "salidas": salidas,

            "total":
                entradas + salidas,
        })

    # Calculamos independientemente
    # la altura de entradas y salidas.

    for dia in actividad_periodo:

        if dia["entradas"] == 0:
            dia["altura_entradas"] = 0
        else:
            dia["altura_entradas"] = max(
                12,
                round(
                    (
                        dia["entradas"]
                        / max_valor_barra
                    )
                    * 100
                )
            )

        if dia["salidas"] == 0:
            dia["altura_salidas"] = 0
        else:
            dia["altura_salidas"] = max(
                12,
                round(
                    (
                        dia["salidas"]
                        / max_valor_barra
                    )
                    * 100
                )
            )

    movimientos_periodo = sum(
        dia["total"]
        for dia in actividad_periodo
    )

    entradas_periodo = sum(
        dia["entradas"]
        for dia in actividad_periodo
    )

    salidas_periodo = sum(
        dia["salidas"]
        for dia in actividad_periodo
    )

    # =====================================================
    # MODALIDAD DE TRABAJO DE HOY
    # =====================================================

    presencial_hoy = conexion.execute("""
        SELECT COUNT(*)

        FROM fichajes

        WHERE fecha_hora IS NOT NULL

          AND substr(
                fecha_hora,
                1,
                10
              ) = ?

          AND tipo = 'entrada'

          AND modalidad = 'presencial'
    """, (hoy_iso,)).fetchone()[0]

    teletrabajo_hoy = conexion.execute("""
        SELECT COUNT(*)

        FROM fichajes

        WHERE fecha_hora IS NOT NULL

          AND substr(
                fecha_hora,
                1,
                10
              ) = ?

          AND tipo = 'entrada'

          AND modalidad = 'teletrabajo'
    """, (hoy_iso,)).fetchone()[0]

    modalidades_hoy = (
        presencial_hoy
        + teletrabajo_hoy
    )

    if modalidades_hoy > 0:

        porcentaje_presencial = round(
            (
                presencial_hoy
                / modalidades_hoy
            )
            * 100
        )

        porcentaje_teletrabajo = (
            100
            - porcentaje_presencial
        )

    else:

        porcentaje_presencial = 0
        porcentaje_teletrabajo = 0

    # =====================================================
    # ACTIVIDAD RECIENTE
    # =====================================================

    actividad_reciente = conexion.execute("""
        SELECT
            e.nombre,
            f.tipo,
            f.modalidad,
            f.fecha,
            f.hora

        FROM fichajes f

        JOIN empleados e
            ON f.empleado_id = e.id

        ORDER BY
            f.id DESC

        LIMIT 6
    """).fetchall()

    conexion.close()

    fecha_actual = (
        ahora.strftime("%d/%m/%Y")
    )

    return render_template(
        "dashboard.html",

        fecha_actual=fecha_actual,

        total_empleados=total_empleados,
        empleados_activos=empleados_activos,

        fichajes_hoy=fichajes_hoy,
        entradas_hoy=entradas_hoy,
        salidas_hoy=salidas_hoy,

        empleados_trabajando=(
            empleados_trabajando
        ),

        trabajadores_actuales=(
            trabajadores_actuales
        ),

        tiempo_trabajado_hoy=(
            tiempo_trabajado_hoy
        ),

        tiempo_hoy_actual=(
            tiempo_hoy_actual
        ),

        incidencias_abiertas=(
            incidencias_abiertas
        ),

        actividad_reciente=(
            actividad_reciente
        ),

        periodo_dias=periodo_dias,

        actividad_periodo=(
            actividad_periodo
        ),

        movimientos_periodo=(
            movimientos_periodo
        ),

        entradas_periodo=(
            entradas_periodo
        ),

        salidas_periodo=(
            salidas_periodo
        ),

        presencial_hoy=presencial_hoy,

        teletrabajo_hoy=(
            teletrabajo_hoy
        ),

        porcentaje_presencial=(
            porcentaje_presencial
        ),

        porcentaje_teletrabajo=(
            porcentaje_teletrabajo
        ),
    )
    # =========================================================
# ACTIVIDAD DE UN DÍA CONCRETO
# =========================================================

@admin_bp.route("/admin/actividad/<fecha>")
def actividad_dia(fecha):
    """
    Muestra todos los movimientos registrados
    en un día concreto.

    La fecha recibida en la URL debe tener
    formato YYYY-MM-DD.
    """

    if not requiere_admin():
        return redirect("/admin/login")

    # =====================================================
    # VALIDAR FECHA
    # =====================================================

    try:
        fecha_dt = datetime.strptime(
            fecha,
            "%Y-%m-%d"
        )

    except ValueError:
        return redirect("/admin")

    hoy = datetime.now().date()

    # No permitimos navegar a fechas futuras.
    if fecha_dt.date() > hoy:
        return redirect("/admin")

    conexion = conectar_db()

    # =====================================================
    # MOVIMIENTOS DEL DÍA
    # =====================================================

    movimientos = conexion.execute("""
        SELECT
            f.id,
            e.nombre,
            f.tipo,
            f.fecha,
            f.hora,
            f.modalidad,
            f.fecha_hora

        FROM fichajes f

        JOIN empleados e
            ON f.empleado_id = e.id

        WHERE f.fecha_hora IS NOT NULL

          AND substr(
                f.fecha_hora,
                1,
                10
              ) = ?

        ORDER BY
            f.fecha_hora DESC,
            f.id DESC
    """, (fecha,)).fetchall()

    # =====================================================
    # ESTADÍSTICAS
    # =====================================================

    total_movimientos = len(
        movimientos
    )

    total_entradas = sum(
        1
        for movimiento in movimientos
        if movimiento[2] == "entrada"
    )

    total_salidas = sum(
        1
        for movimiento in movimientos
        if movimiento[2] == "salida"
    )

    empleados_unicos = len({
        movimiento[1]
        for movimiento in movimientos
    })

    conexion.close()

    # =====================================================
    # NAVEGACIÓN ENTRE DÍAS
    # =====================================================

    fecha_anterior = (
        fecha_dt.date()
        - timedelta(days=1)
    )

    fecha_siguiente = (
        fecha_dt.date()
        + timedelta(days=1)
    )

    fecha_anterior_iso = (
        fecha_anterior.strftime(
            "%Y-%m-%d"
        )
    )

    # Si el siguiente día está en el futuro,
    # no generamos enlace.
    if fecha_siguiente <= hoy:

        fecha_siguiente_iso = (
            fecha_siguiente.strftime(
                "%Y-%m-%d"
            )
        )

    else:
        fecha_siguiente_iso = None

    fecha_formateada = (
        fecha_dt.strftime(
            "%d/%m/%Y"
        )
    )

    # =====================================================
    # RENDER
    # =====================================================

    return render_template(
        "actividad_dia.html",

        fecha=fecha,

        fecha_formateada=(
            fecha_formateada
        ),

        fecha_anterior=(
            fecha_anterior_iso
        ),

        fecha_siguiente=(
            fecha_siguiente_iso
        ),

        movimientos=movimientos,

        total_movimientos=(
            total_movimientos
        ),

        total_entradas=(
            total_entradas
        ),

        total_salidas=(
            total_salidas
        ),

        empleados_unicos=(
            empleados_unicos
        ),
    )


# =========================================================
# REGISTROS
# =========================================================
@admin_bp.route("/admin/registros")
def registros():
    """Historial completo de entradas y salidas."""

    if not requiere_admin():
        return redirect("/admin/login")

    conexion = conectar_db()

    fichajes = conexion.execute("""
        SELECT
            empleados.nombre,
            fichajes.tipo,
            fichajes.fecha,
            fichajes.hora,
            fichajes.firma,
            fichajes.modalidad
        FROM fichajes
        JOIN empleados
            ON fichajes.empleado_id = empleados.id
        ORDER BY fichajes.id DESC
    """).fetchall()

    conexion.close()

    return render_template(
        "registros.html",
        fichajes=fichajes
    )


    # =====================================================
    # EMPLEADOS PARA EL SELECTOR
    # =====================================================

    empleados = conexion.execute("""
        SELECT
            id,
            nombre

        FROM empleados

        ORDER BY
            nombre ASC
    """).fetchall()

    # =====================================================
    # CONSULTA DINÁMICA
    # =====================================================

    consulta = """
        SELECT
            f.id,
            e.nombre,
            f.tipo,
            f.fecha,
            f.hora,
            f.firma,
            f.modalidad,
            f.fecha_hora

        FROM fichajes f

        JOIN empleados e
            ON f.empleado_id = e.id

        WHERE 1 = 1
    """

    parametros = []

    # -----------------------------------------------------
    # FILTRO EMPLEADO
    # -----------------------------------------------------

    if empleado_filtro:

        consulta += """
            AND f.empleado_id = ?
        """

        parametros.append(
            empleado_filtro
        )

    # -----------------------------------------------------
    # FILTRO TIPO
    # -----------------------------------------------------

    if tipo_filtro in {
        "entrada",
        "salida"
    }:

        consulta += """
            AND f.tipo = ?
        """

        parametros.append(
            tipo_filtro
        )

    # -----------------------------------------------------
    # FILTRO MODALIDAD
    # -----------------------------------------------------

    if modalidad_filtro in {
        "presencial",
        "teletrabajo"
    }:

        consulta += """
            AND f.modalidad = ?
        """

        parametros.append(
            modalidad_filtro
        )

    # -----------------------------------------------------
    # FECHA DESDE
    #
    # Utilizamos fecha_hora porque está guardada
    # en formato ISO y permite comparar correctamente.
    # -----------------------------------------------------

    if fecha_desde:

        consulta += """
            AND f.fecha_hora IS NOT NULL
            AND substr(
                f.fecha_hora,
                1,
                10
            ) >= ?
        """

        parametros.append(
            fecha_desde
        )

    # -----------------------------------------------------
    # FECHA HASTA
    # -----------------------------------------------------

    if fecha_hasta:

        consulta += """
            AND f.fecha_hora IS NOT NULL
            AND substr(
                f.fecha_hora,
                1,
                10
            ) <= ?
        """

        parametros.append(
            fecha_hasta
        )

    # =====================================================
    # ORDEN
    # =====================================================

    consulta += """
        ORDER BY
            f.id DESC
    """

    fichajes = conexion.execute(
        consulta,
        parametros
    ).fetchall()

    conexion.close()

    # =====================================================
    # RENDER
    # =====================================================

    return render_template(
        "registros.html",

        fichajes=fichajes,
        empleados=empleados,

        empleado_filtro=(
            empleado_filtro
        ),

        tipo_filtro=(
            tipo_filtro
        ),

        modalidad_filtro=(
            modalidad_filtro
        ),

        fecha_desde=(
            fecha_desde
        ),

        fecha_hasta=(
            fecha_hasta
        ),
    )