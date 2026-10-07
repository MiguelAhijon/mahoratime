from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request

from backend.database import conectar_db


fichajes_bp = Blueprint("fichajes", __name__)


@fichajes_bp.route("/")
def inicio():
    conexion = conectar_db()

    empleados = conexion.execute("""
        SELECT
            e.id,
            e.nombre,
            (
                SELECT f.tipo
                FROM fichajes f
                WHERE f.empleado_id = e.id
                ORDER BY f.id DESC
                LIMIT 1
            ) AS ultimo_tipo,
            (
                SELECT f.modalidad
                FROM fichajes f
                WHERE f.empleado_id = e.id
                ORDER BY f.id DESC
                LIMIT 1
            ) AS ultima_modalidad
        FROM empleados e
        WHERE e.activo = 1
        ORDER BY e.nombre
    """).fetchall()

    conexion.close()

    return render_template(
        "index.html",
        empleados=empleados
    )


@fichajes_bp.route("/fichar", methods=["POST"])
def fichar():
    empleado_id = request.form.get("empleado")
    tipo = request.form.get("tipo")
    firma = request.form.get("firma", "")
    modalidad = request.form.get("modalidad", "")

    if not empleado_id:
        flash("Debes seleccionar un empleado.", "error")
        return redirect("/")

    if tipo not in ("entrada", "salida"):
        flash("El tipo de fichaje no es válido.", "error")
        return redirect("/")

    if not firma:
        flash("Debes firmar antes de realizar el fichaje.", "error")
        return redirect("/")

    conexion = conectar_db()

    empleado = conexion.execute("""
        SELECT id, nombre
        FROM empleados
        WHERE id = ?
        AND activo = 1
    """, (empleado_id,)).fetchone()

    if not empleado:
        conexion.close()
        flash(
            "El empleado seleccionado no existe o está inactivo.",
            "error"
        )
        return redirect("/")

    ultimo_fichaje = conexion.execute("""
        SELECT tipo, modalidad
        FROM fichajes
        WHERE empleado_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (empleado_id,)).fetchone()

    if not ultimo_fichaje and tipo == "salida":
        conexion.close()
        flash(
            "No puedes registrar una salida sin una entrada previa.",
            "error"
        )
        return redirect("/")

    if ultimo_fichaje and ultimo_fichaje[0] == tipo:
        conexion.close()

        if tipo == "entrada":
            flash(
                "Ya existe una entrada abierta para este empleado.",
                "error"
            )
        else:
            flash(
                "No puedes registrar dos salidas consecutivas.",
                "error"
            )

        return redirect("/")

    if tipo == "entrada":
        if modalidad not in ("presencial", "teletrabajo"):
            conexion.close()
            flash(
                "Debes seleccionar si trabajas presencialmente "
                "o mediante teletrabajo.",
                "error"
            )
            return redirect("/")
    else:
        modalidad = ultimo_fichaje[1]

    ahora = datetime.now()
    fecha = ahora.strftime("%d/%m/%Y")
    hora = ahora.strftime("%H:%M:%S")
    fecha_hora = ahora.strftime("%Y-%m-%d %H:%M:%S")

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
        tipo,
        fecha,
        hora,
        firma,
        fecha_hora,
        modalidad,
    ))

    conexion.commit()
    conexion.close()

    nombre_empleado = empleado[1]

    if tipo == "entrada":
        modalidad_texto = (
            "Teletrabajo"
            if modalidad == "teletrabajo"
            else "Presencial"
        )

        flash(
            f"Entrada de {nombre_empleado} registrada "
            f"correctamente a las {hora}. "
            f"Modalidad: {modalidad_texto}.",
            "exito"
        )
    else:
        flash(
            f"Salida de {nombre_empleado} registrada "
            f"correctamente a las {hora}.",
            "exito"
        )

    return redirect("/")
