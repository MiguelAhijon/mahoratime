from flask import Blueprint, redirect, render_template, request, session
from werkzeug.security import check_password_hash

from backend.database import conectar_db


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/admin/login", methods=["GET", "POST"])
def login_admin():
    mensaje_error = None

    if request.method == "POST":
        usuario = request.form.get("usuario")
        password = request.form.get("password")

        conexion = conectar_db()

        administrador = conexion.execute("""
            SELECT id, usuario, password_hash
            FROM administradores
            WHERE usuario = ?
        """, (usuario,)).fetchone()

        conexion.close()

        if administrador and check_password_hash(
            administrador[2],
            password
        ):
            session["admin_id"] = administrador[0]
            return redirect("/admin")

        mensaje_error = "Usuario o contraseña incorrectos."

    return render_template(
        "login.html",
        mensaje_error=mensaje_error
    )


@auth_bp.route("/admin/logout")
def logout_admin():
    session.pop("admin_id", None)
    return redirect("/admin/login")
