from flask import Blueprint, flash, redirect, render_template, request, session

from backend.database import conectar_db


empleados_bp = Blueprint("empleados", __name__)


def requiere_admin():
    return "admin_id" in session


@empleados_bp.route("/admin/empleados")
def gestionar_empleados():
    if not requiere_admin():
        return redirect("/admin/login")

    conexion = conectar_db()

    empleados = conexion.execute("""
        SELECT id, nombre, activo
        FROM empleados
        ORDER BY nombre
    """).fetchall()

    conexion.close()

    return render_template(
        "empleados.html",
        empleados=empleados
    )


@empleados_bp.route("/admin/empleados/nuevo", methods=["POST"])
def nuevo_empleado():
    if not requiere_admin():
        return redirect("/admin/login")

    nombre = request.form.get("nombre", "").strip()

    if not nombre:
        flash("El nombre del empleado no puede estar vacío.", "error")
        return redirect("/admin/empleados")

    conexion = conectar_db()

    conexion.execute("""
        INSERT INTO empleados (nombre)
        VALUES (?)
    """, (nombre,))

    conexion.commit()
    conexion.close()

    flash("Empleado añadido correctamente.", "exito")
    return redirect("/admin/empleados")


@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/estado",
    methods=["POST"]
)
def cambiar_estado_empleado(empleado_id):
    if not requiere_admin():
        return redirect("/admin/login")

    conexion = conectar_db()

    empleado = conexion.execute("""
        SELECT activo
        FROM empleados
        WHERE id = ?
    """, (empleado_id,)).fetchone()

    if not empleado:
        conexion.close()
        flash("El empleado no existe.", "error")
        return redirect("/admin/empleados")

    nuevo_estado = 0 if empleado[0] == 1 else 1

    conexion.execute("""
        UPDATE empleados
        SET activo = ?
        WHERE id = ?
    """, (nuevo_estado, empleado_id))

    conexion.commit()
    conexion.close()

    flash("Estado del empleado actualizado.", "exito")
    return redirect("/admin/empleados")


@empleados_bp.route(
    "/admin/empleados/<int:empleado_id>/editar",
    methods=["GET", "POST"]
)
def editar_empleado(empleado_id):
    if not requiere_admin():
        return redirect("/admin/login")

    conexion = conectar_db()

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()

        if not nombre:
            conexion.close()
            flash("El nombre no puede estar vacío.", "error")
            return redirect(
                f"/admin/empleados/{empleado_id}/editar"
            )

        conexion.execute("""
            UPDATE empleados
            SET nombre = ?
            WHERE id = ?
        """, (nombre, empleado_id))

        conexion.commit()
        conexion.close()

        flash("Empleado actualizado correctamente.", "exito")
        return redirect("/admin/empleados")

    empleado = conexion.execute("""
        SELECT id, nombre
        FROM empleados
        WHERE id = ?
    """, (empleado_id,)).fetchone()

    conexion.close()

    if not empleado:
        return redirect("/admin/empleados")

    return render_template(
        "editar_empleado.html",
        empleado=empleado
    )
