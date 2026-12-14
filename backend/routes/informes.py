import csv
from io import BytesIO, StringIO

from flask import (
    Blueprint,
    Response,
    redirect,
    render_template,
    request,
    send_file,
    session,
)

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.database import conectar_db

from backend.services.jornadas_service import (
    calcular_jornadas,
    filtrar_jornadas,
)

from backend.services.informes_service import (
    calcular_resumen_empleados,
    calcular_resumen_general,
)


informes_bp = Blueprint(
    "informes",
    __name__
)


def obtener_datos_informe():
    """
    Obtiene las jornadas y aplica los filtros recibidos
    por parámetros GET.

    Esta función se reutiliza para HTML, CSV, Excel y PDF.
    """
    empresa_id = session["empresa_id"]
    empleado_filtro = request.args.get(
        "empleado",
        ""
    )

    modalidad_filtro = request.args.get(
        "modalidad",
        ""
    )

    fecha_desde = request.args.get(
        "desde",
        ""
    )

    fecha_hasta = request.args.get(
        "hasta",
        ""
    )

    conexion = conectar_db()

    empleados = conexion.execute("""
    SELECT id, nombre
    FROM empleados
    WHERE empresa_id = ?
    ORDER BY nombre
""", (
    empresa_id,
    )).fetchall()

    fichajes = conexion.execute("""
    SELECT
        fichajes.id,
        empleados.id,
        empleados.nombre,
        fichajes.tipo,
        fichajes.fecha,
        fichajes.hora,
        fichajes.fecha_hora,
        fichajes.modalidad, fichajes.origen_fichaje
    FROM fichajes
    JOIN empleados
        ON fichajes.empleado_id = empleados.id
    WHERE fichajes.fecha_hora IS NOT NULL
    AND empleados.empresa_id = ?
    ORDER BY fichajes.fecha_hora ASC
""", (
    empresa_id,
)).fetchall()

    from backend.services.descansos_service import tiempos
    descansos = tiempos(conexion, empresa_id)
    conexion.commit()
    conexion.close()

    jornadas = calcular_jornadas(
        fichajes, descansos
    )

    jornadas_filtradas = filtrar_jornadas(
        jornadas,
        empleado_filtro=empleado_filtro,
        modalidad_filtro=modalidad_filtro,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )

    return {
        "empleados": empleados,
        "jornadas": jornadas_filtradas,
        "empleado_filtro": empleado_filtro,
        "modalidad_filtro": modalidad_filtro,
        "fecha_desde": fecha_desde,
        "fecha_hasta": fecha_hasta,
    }


@informes_bp.route("/admin/informes")
def informes():

    if "admin_id" not in session or "empresa_id" not in session:
        return redirect("/admin/login")

    datos = obtener_datos_informe()

    resumen_empleados = calcular_resumen_empleados(
        datos["jornadas"]
    )

    resumen_general = calcular_resumen_general(
        datos["jornadas"]
    )

    return render_template(
        "informes.html",
        empleados=datos["empleados"],
        jornadas=datos["jornadas"],
        resumen_empleados=resumen_empleados,
        resumen_general=resumen_general,
        empleado_filtro=datos["empleado_filtro"],
        modalidad_filtro=datos["modalidad_filtro"],
        fecha_desde=datos["fecha_desde"],
        fecha_hasta=datos["fecha_hasta"],
    )


# ==========================================================
# CSV
# ==========================================================

@informes_bp.route("/admin/informes/csv")
def exportar_csv():

    if "admin_id" not in session or "empresa_id" not in session:
        return redirect("/admin/login")

    datos = obtener_datos_informe()

    salida = StringIO()

    # utf-8-sig permite que Excel abra correctamente
    # caracteres como á, é, í, ó, ú y ñ.
    escritor = csv.writer(
        salida,
        delimiter=";"
    )

    escritor.writerow([
        "Empleado",
        "Fecha",
        "Entrada",
        "Salida",
        "Modalidad",
        "Tiempo trabajado",
    ])

    for jornada in datos["jornadas"]:

        modalidad = (
            "Presencial"
            if jornada["modalidad"] == "presencial"
            else "Teletrabajo"
            if jornada["modalidad"] == "teletrabajo"
            else "Sin especificar"
        )

        escritor.writerow([
            jornada["nombre"],
            jornada["fecha"],
            jornada["entrada"],
            jornada["salida"],
            modalidad,
            jornada["duracion_texto"],
        ])

    contenido = salida.getvalue()
    salida.close()

    return Response(
        "\ufeff" + contenido,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                "attachment; filename=informe_jornadas.csv"
        },
    )


# ==========================================================
# EXCEL
# ==========================================================

@informes_bp.route("/admin/informes/excel")
def exportar_excel():

    if "admin_id" not in session or "empresa_id" not in session:
        return redirect("/admin/login")

    datos = obtener_datos_informe()

    resumen_general = calcular_resumen_general(
        datos["jornadas"]
    )

    libro = Workbook()

    hoja = libro.active
    hoja.title = "Informe de jornadas"

    # Título
    hoja.merge_cells(
        "A1:F1"
    )

    titulo = hoja["A1"]
    titulo.value = "Informe de jornadas laborales"
    titulo.font = Font(
        bold=True,
        size=16
    )
    titulo.alignment = Alignment(
        horizontal="center"
    )

    # Resumen
    hoja["A3"] = "Días trabajados"
    hoja["B3"] = resumen_general["dias_trabajados"]

    hoja["A4"] = "Tiempo total"
    hoja["B4"] = resumen_general["tiempo_total"]

    hoja["A5"] = "Media diaria"
    hoja["B5"] = resumen_general["media_diaria"]

    hoja["D3"] = "Tramos"
    hoja["E3"] = resumen_general["numero_tramos"]

    hoja["D4"] = "Presencial"
    hoja["E4"] = resumen_general["tiempo_presencial"]

    hoja["D5"] = "Teletrabajo"
    hoja["E5"] = resumen_general["tiempo_teletrabajo"]

    # Cabecera de detalle
    fila_cabecera = 8

    cabeceras = [
        "Empleado",
        "Fecha",
        "Entrada",
        "Salida",
        "Modalidad",
        "Tiempo trabajado",
    ]

    for columna, texto in enumerate(
        cabeceras,
        start=1
    ):
        celda = hoja.cell(
            row=fila_cabecera,
            column=columna,
            value=texto
        )

        celda.font = Font(
            bold=True
        )

        celda.alignment = Alignment(
            horizontal="center"
        )

    # Jornadas
    fila = fila_cabecera + 1

    for jornada in datos["jornadas"]:

        modalidad = (
            "Presencial"
            if jornada["modalidad"] == "presencial"
            else "Teletrabajo"
            if jornada["modalidad"] == "teletrabajo"
            else "Sin especificar"
        )

        valores = [
            jornada["nombre"],
            jornada["fecha"],
            jornada["entrada"],
            jornada["salida"],
            modalidad,
            jornada["duracion_texto"],
        ]

        for columna, valor in enumerate(
            valores,
            start=1
        ):
            hoja.cell(
                row=fila,
                column=columna,
                value=valor
            )

        fila += 1

    # Anchura de columnas
    anchuras = {
        "A": 25,
        "B": 14,
        "C": 14,
        "D": 14,
        "E": 18,
        "F": 20,
    }

    for columna, anchura in anchuras.items():
        hoja.column_dimensions[
            columna
        ].width = anchura

    # Inmoviliza la cabecera al desplazarse
    hoja.freeze_panes = "A9"

    archivo = BytesIO()

    libro.save(
        archivo
    )

    archivo.seek(0)

    return send_file(
        archivo,
        as_attachment=True,
        download_name="informe_jornadas.xlsx",
        mimetype=(
            "application/"
            "vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )


# ==========================================================
# PDF
# ==========================================================

@informes_bp.route("/admin/informes/pdf")
def exportar_pdf():

    if "admin_id" not in session or "empresa_id" not in session:
        return redirect("/admin/login")

    datos = obtener_datos_informe()

    resumen = calcular_resumen_general(
        datos["jornadas"]
    )

    archivo = BytesIO()

    documento = SimpleDocTemplate(
        archivo,
        pagesize=landscape(A4),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )

    estilos = getSampleStyleSheet()

    elementos = []

    elementos.append(
        Paragraph(
            "Informe de jornadas laborales",
            estilos["Title"]
        )
    )

    elementos.append(
        Spacer(
            1,
            0.4 * cm
        )
    )

    resumen_datos = [
        [
            "Días trabajados",
            "Tiempo total",
            "Media diaria",
            "Tramos",
            "Presencial",
            "Teletrabajo",
        ],
        [
            str(resumen["dias_trabajados"]),
            resumen["tiempo_total"],
            resumen["media_diaria"],
            str(resumen["numero_tramos"]),
            resumen["tiempo_presencial"],
            resumen["tiempo_teletrabajo"],
        ],
    ]

    tabla_resumen = Table(
        resumen_datos,
        repeatRows=1
    )

    tabla_resumen.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.lightgrey
            ),
            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),
            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.grey
            ),
            (
                "PADDING",
                (0, 0),
                (-1, -1),
                7
            ),
        ])
    )

    elementos.append(
        tabla_resumen
    )

    elementos.append(
        Spacer(
            1,
            0.7 * cm
        )
    )

    detalle = [[
        "Empleado",
        "Fecha",
        "Entrada",
        "Salida",
        "Modalidad",
        "Tiempo",
    ]]

    for jornada in datos["jornadas"]:

        modalidad = (
            "Presencial"
            if jornada["modalidad"] == "presencial"
            else "Teletrabajo"
            if jornada["modalidad"] == "teletrabajo"
            else "Sin especificar"
        )

        detalle.append([
            jornada["nombre"],
            jornada["fecha"],
            jornada["entrada"],
            jornada["salida"],
            modalidad,
            jornada["duracion_texto"],
        ])

    if len(detalle) == 1:
        detalle.append([
            "Sin datos",
            "-",
            "-",
            "-",
            "-",
            "-",
        ])

    tabla_detalle = Table(
        detalle,
        repeatRows=1,
        colWidths=[
            5 * cm,
            3 * cm,
            3 * cm,
            3 * cm,
            4 * cm,
            4 * cm,
        ],
    )

    tabla_detalle.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.lightgrey
            ),
            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.grey
            ),
            (
                "ALIGN",
                (1, 1),
                (-1, -1),
                "CENTER"
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "PADDING",
                (0, 0),
                (-1, -1),
                6
            ),
        ])
    )

    elementos.append(
        tabla_detalle
    )

    documento.build(
        elementos
    )

    archivo.seek(0)

    return send_file(
        archivo,
        as_attachment=True,
        download_name="informe_jornadas.pdf",
        mimetype="application/pdf",
    )