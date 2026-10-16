from math import ceil
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    redirect,
    render_template,
    request,
    session,
)

from backend.database import conectar_db


datos_bp = Blueprint(
    "datos",
    __name__,
)


def requiere_admin():
    """
    Comprueba que exista una sesión
    de administrador activa y vinculada
    a una empresa.
    """

    return (
        "admin_id" in session
        and "empresa_id" in session
    )


def obtener_tamano_db():
    """
    Devuelve el tamaño de la base de datos
    en un formato legible.

    Este dato representa el tamaño físico
    completo de la base de datos.
    """

    ruta_db = current_app.config.get(
        "DATABASE_PATH"
    )

    if ruta_db is None:
        ruta_db = (
            Path(__file__)
            .resolve()
            .parent
            .parent
            .parent
            / "control_horario.db"
        )

    ruta_db = Path(ruta_db)

    if not ruta_db.exists():
        return "0 KB"

    tamano = ruta_db.stat().st_size

    if tamano < 1024:
        return f"{tamano} B"

    if tamano < 1024 * 1024:
        return (
            f"{tamano / 1024:.1f} KB"
        )

    return (
        f"{tamano / (1024 * 1024):.1f} MB"
    )


@datos_bp.route("/admin/datos")
def explorador_datos():
    """
    Explorador visual de los datos
    pertenecientes a la empresa del
    administrador autenticado.

    Esta pantalla es exclusivamente de lectura.
    No permite ejecutar SQL ni modificar
    directamente la base de datos.
    """

    if not requiere_admin():
        return redirect("/admin/login")

    empresa_id = session["empresa_id"]

    conexion = conectar_db()

    try:

        # =====================================================
        # RESUMEN GENERAL
        # =====================================================

        total_empleados = conexion.execute("""
            SELECT COUNT(*)
            FROM empleados
            WHERE empresa_id = ?
        """, (
            empresa_id,
        )).fetchone()[0]

        empleados_activos = conexion.execute("""
            SELECT COUNT(*)
            FROM empleados
            WHERE empresa_id = ?
              AND activo = 1
        """, (
            empresa_id,
        )).fetchone()[0]

        total_fichajes = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
        """, (
            empresa_id,
        )).fetchone()[0]

        total_correcciones = conexion.execute("""
            SELECT COUNT(*)
            FROM correcciones c
            JOIN fichajes f
                ON f.id = c.fichaje_id
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
        """, (
            empresa_id,
        )).fetchone()[0]

        total_entradas = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
              AND f.tipo = 'entrada'
        """, (
            empresa_id,
        )).fetchone()[0]

        total_salidas = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
              AND f.tipo = 'salida'
        """, (
            empresa_id,
        )).fetchone()[0]

        total_presencial = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
              AND f.modalidad = 'presencial'
        """, (
            empresa_id,
        )).fetchone()[0]

        total_teletrabajo = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
              AND f.modalidad = 'teletrabajo'
        """, (
            empresa_id,
        )).fetchone()[0]

        total_sin_modalidad = conexion.execute("""
            SELECT COUNT(*)
            FROM fichajes f
            JOIN empleados e
                ON e.id = f.empleado_id
            WHERE e.empresa_id = ?
              AND (
                    f.modalidad IS NULL
                    OR f.modalidad = ''
                    OR f.modalidad NOT IN (
                        'presencial',
                        'teletrabajo'
                    )
              )
        """, (
            empresa_id,
        )).fetchone()[0]

        # =====================================================
        # FILTROS
        # =====================================================

        busqueda = request.args.get(
            "q",
            "",
        ).strip()

        tipo = request.args.get(
            "tipo",
            "",
        ).strip().lower()

        modalidad = request.args.get(
            "modalidad",
            "",
        ).strip().lower()

        fecha_desde = request.args.get(
            "desde",
            "",
        ).strip()

        fecha_hasta = request.args.get(
            "hasta",
            "",
        ).strip()

        try:
            pagina = int(
                request.args.get(
                    "pagina",
                    1,
                )
            )

        except (TypeError, ValueError):
            pagina = 1

        pagina = max(
            1,
            pagina,
        )

        por_pagina = 20

        # =====================================================
        # CONSULTA DE FICHAJES
        # =====================================================

        condiciones = [
            "e.empresa_id = ?"
        ]

        parametros = [
            empresa_id
        ]

        if busqueda:

            condiciones.append("""
                (
                    LOWER(e.nombre)
                    LIKE LOWER(?)
                    OR CAST(f.id AS TEXT)
                    LIKE ?
                )
            """)

            patron = (
                f"%{busqueda}%"
            )

            parametros.extend([
                patron,
                patron,
            ])

        if tipo in {
            "entrada",
            "salida",
        }:

            condiciones.append(
                "f.tipo = ?"
            )

            parametros.append(
                tipo
            )

        if modalidad in {
            "presencial",
            "teletrabajo",
        }:

            condiciones.append(
                "f.modalidad = ?"
            )

            parametros.append(
                modalidad
            )

        if fecha_desde:

            condiciones.append("""
                f.fecha_hora IS NOT NULL
                AND substr(
                    f.fecha_hora,
                    1,
                    10
                ) >= ?
            """)

            parametros.append(
                fecha_desde
            )

        if fecha_hasta:

            condiciones.append("""
                f.fecha_hora IS NOT NULL
                AND substr(
                    f.fecha_hora,
                    1,
                    10
                ) <= ?
            """)

            parametros.append(
                fecha_hasta
            )

        where_sql = (
            "WHERE "
            + " AND ".join(
                condiciones
            )
        )

        consulta_total = f"""
            SELECT COUNT(*)

            FROM fichajes f

            JOIN empleados e
                ON e.id = f.empleado_id

            {where_sql}
        """

        fichajes_filtrados = (
            conexion.execute(
                consulta_total,
                parametros,
            ).fetchone()[0]
        )

        total_paginas = max(
            1,
            ceil(
                fichajes_filtrados
                / por_pagina
            ),
        )

        if pagina > total_paginas:
            pagina = total_paginas

        offset = (
            pagina - 1
        ) * por_pagina

        consulta_fichajes = f"""
            SELECT
                f.id,
                e.nombre,
                f.tipo,
                f.fecha,
                f.hora,
                f.modalidad,
                f.fecha_hora,
                CASE
                    WHEN f.firma IS NOT NULL
                         AND f.firma != ''
                    THEN 1
                    ELSE 0
                END AS tiene_firma

            FROM fichajes f

            JOIN empleados e
                ON e.id = f.empleado_id

            {where_sql}

            ORDER BY
                f.id DESC

            LIMIT ?
            OFFSET ?
        """

        parametros_fichajes = (
            list(parametros)
            + [
                por_pagina,
                offset,
            ]
        )

        fichajes = conexion.execute(
            consulta_fichajes,
            parametros_fichajes,
        ).fetchall()

        # =====================================================
        # EMPLEADOS
        # =====================================================

        empleados = conexion.execute("""
            SELECT
                e.id,
                e.nombre,
                e.activo,
                COUNT(f.id) AS total_fichajes,
                MAX(f.fecha_hora)
                    AS ultimo_fichaje

            FROM empleados e

            LEFT JOIN fichajes f
                ON f.empleado_id = e.id

            WHERE e.empresa_id = ?

            GROUP BY
                e.id,
                e.nombre,
                e.activo

            ORDER BY
                e.activo DESC,
                e.nombre ASC
        """, (
            empresa_id,
        )).fetchall()

        # =====================================================
        # CORRECCIONES / AUDITORÍA
        # =====================================================

        correcciones = conexion.execute("""
            SELECT
                c.id,
                c.fichaje_id,
                c.accion,
                c.motivo,
                c.fecha_correccion,
                a.usuario

            FROM correcciones c

            JOIN fichajes f
                ON f.id = c.fichaje_id

            JOIN empleados e
                ON e.id = f.empleado_id

            LEFT JOIN administradores a
                ON a.id = c.administrador_id

            WHERE e.empresa_id = ?

            ORDER BY
                c.id DESC

            LIMIT 20
        """, (
            empresa_id,
        )).fetchall()

        # =====================================================
        # INTEGRIDAD SQLITE
        # =====================================================

        integridad = conexion.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        estado_integridad = (
            integridad is not None
            and integridad[0] == "ok"
        )

    finally:

        conexion.close()

    current_app.logger.info(
        "Explorador de datos consultado."
    )

    return render_template(
        "datos.html",

        total_empleados=total_empleados,
        empleados_activos=empleados_activos,
        total_fichajes=total_fichajes,
        total_correcciones=total_correcciones,

        total_entradas=total_entradas,
        total_salidas=total_salidas,

        total_presencial=total_presencial,
        total_teletrabajo=total_teletrabajo,
        total_sin_modalidad=total_sin_modalidad,

        fichajes=fichajes,
        empleados=empleados,
        correcciones=correcciones,

        fichajes_filtrados=fichajes_filtrados,

        busqueda=busqueda,
        tipo=tipo,
        modalidad=modalidad,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,

        pagina=pagina,
        total_paginas=total_paginas,

        estado_integridad=estado_integridad,
        tamano_db=obtener_tamano_db(),
    )