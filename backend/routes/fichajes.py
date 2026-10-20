from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from backend.database import conectar_db


from backend.services.empresa_service import (
    obtener_empresa_activa_por_slug,
)


from backend.services.terminal_service import (
    obtener_terminal_por_id,
)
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


@fichajes_bp.route("/e/<slug>")
def inicio_empresa(slug):
    conexion = conectar_db()

    try:
        empresa = obtener_empresa_activa_por_slug(conexion, slug)
        if empresa is None:
            return render_template("errors/404.html"), 404

        empresa_id = empresa[0]
        terminal_id = session.get("terminal_id")
        terminal_empresa_id = session.get("terminal_empresa_id")

        if not terminal_id or terminal_empresa_id != empresa_id:
            return (
                "Este navegador no está autorizado como terminal de esta empresa.",
                403,
            )

        terminal = obtener_terminal_por_id(conexion, terminal_id)
        if terminal is None or terminal[1] != empresa_id:
            session.pop("terminal_id", None)
            session.pop("terminal_empresa_id", None)
            return "La autorización de este terminal ya no es válida.", 403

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
            WHERE e.empresa_id = ?
            AND e.activo = 1
            ORDER BY e.nombre
        """, (empresa_id,)).fetchall()

        return render_template(
            "terminal.html",
            empleados=empleados,
            terminal_nombre=terminal[2],
        )
    finally:
        conexion.close()

@fichajes_bp.route("/e/<slug>/fichar", methods=["POST"])
def fichar_empresa(slug):
    conexion = conectar_db()

    try:
        empresa = obtener_empresa_activa_por_slug(
            conexion,
            slug,
        )

        if empresa is None:
            return render_template("errors/404.html"), 404

        empleado_id = request.form.get("empleado")

        empleado = conexion.execute("""
            SELECT id
            FROM empleados
            WHERE id = ?
            AND empresa_id = ?
            AND activo = 1
            LIMIT 1
        """, (
            empleado_id,
            empresa[0],
        )).fetchone()

        if empleado is None:
            flash(
                "El empleado seleccionado no pertenece a esta empresa.",
                "error",
            )
            return redirect(
                url_for(
                    "fichajes.inicio_empresa",
                    slug=empresa[3],
                )
            )

        return fichar()

    finally:
        conexion.close()

@fichajes_bp.route("/fichar", methods=["POST"])
def fichar():
    empleado_id = request.form.get("empleado")
    tipo = request.form.get("tipo")
    firma = request.form.get("firma", "")
    modalidad = request.form.get("modalidad", "")

    autorizacion_fichaje = request.form.get(
        "autorizacion_fichaje",
        "",
    ).strip()

    # ========================================================
    # VALIDACIONES BÁSICAS
    # ========================================================

    if not empleado_id:
        flash(
            "Debes seleccionar un empleado.",
            "error"
        )
        return redirect("/")

    if tipo not in (
        "entrada",
        "salida",
    ):
        flash(
            "El tipo de fichaje no es válido.",
            "error"
        )
        return redirect("/")

    if not firma:
        flash(
            "Debes firmar antes de realizar el fichaje.",
            "error"
        )
        return redirect("/")

    if not autorizacion_fichaje:
        flash(
            "Debes verificar tu identidad con tu passkey "
            "antes de realizar el fichaje.",
            "error"
        )
        return redirect("/")

    conexion = conectar_db()

    try:
        empleado = conexion.execute("""
            SELECT
                id,
                nombre
            FROM empleados
            WHERE id = ?
            AND activo = 1
        """, (
            empleado_id,
        )).fetchone()

        if not empleado:
            flash(
                "El empleado seleccionado no existe "
                "o está inactivo.",
                "error"
            )
            return redirect("/")

        # ====================================================
        # COMPROBACIÓN DE AUTORIZACIÓN WEBAUTHN
        # ====================================================

        desafio = conexion.execute("""
            SELECT
                id,
                empleado_id,
                tipo,
                modalidad,
                fecha_expiracion,
                usado,
                origen,
                verificado,
                credential_id,
                terminal_id
            FROM desafios_fichaje
            WHERE token = ?
        """, (
            autorizacion_fichaje,
        )).fetchone()

        if not desafio:
            flash(
                "La autorización de identidad no existe.",
                "error"
            )
            return redirect("/")

        if desafio[5] == 1:
            flash(
                "La autorización de identidad ya ha sido utilizada.",
                "error"
            )
            return redirect("/")

        if desafio[7] != 1:
            flash(
                "La identidad del empleado no ha sido verificada.",
                "error"
            )
            return redirect("/")

        if not desafio[8]:
            flash(
                "La autorización no contiene una passkey verificada.",
                "error"
            )
            return redirect("/")
        terminal = None

        if desafio[6] == "terminal":
            terminal_id = desafio[9]

            if not terminal_id:
                flash(
                    "La autorización no está vinculada "
                    "a un terminal válido.",
                    "error"
                )
                return redirect("/")

            terminal = conexion.execute("""
                SELECT
                    t.id,
                    t.empresa_id,
                    t.token
                FROM terminales t
                JOIN empresas e
                    ON e.id = t.empresa_id
                WHERE t.id = ?
                AND t.activo = 1
                AND e.activo = 1
                LIMIT 1
            """, (
                terminal_id,
            )).fetchone()

            if not terminal:
                flash(
                    "El terminal asociado a la autorización "
                    "no existe o está desactivado.",
                    "error"
                )
                return redirect("/")

            empleado_empresa = conexion.execute("""
                SELECT empresa_id
                FROM empleados
                WHERE id = ?
                AND activo = 1
            """, (
                empleado_id,
            )).fetchone()

            if (
                not empleado_empresa
                or empleado_empresa[0] != terminal[1]
            ):
                flash(
                    "El empleado no pertenece a la empresa "
                    "de este terminal.",
                    "error"
                )
                return redirect("/")

        try:
            fecha_expiracion = datetime.strptime(
                desafio[4],
                "%Y-%m-%d %H:%M:%S",
            )
        except (
            TypeError,
            ValueError,
        ):
            flash(
                "La autorización de identidad no es válida.",
                "error"
            )
            return redirect("/")

        if datetime.now() > fecha_expiracion:
            flash(
                "La autorización de identidad ha caducado. "
                "Vuelve a identificarte.",
                "error"
            )
            return redirect("/")

        try:
            empleado_id_numero = int(
                empleado_id
            )
        except (
            TypeError,
            ValueError,
        ):
            flash(
                "El empleado seleccionado no es válido.",
                "error"
            )
            return redirect("/")

        if desafio[1] != empleado_id_numero:
            flash(
                "La autorización no pertenece al empleado "
                "seleccionado.",
                "error"
            )
            return redirect("/")

        if desafio[2] != tipo:
            flash(
                "La autorización no corresponde al tipo "
                "de fichaje solicitado.",
                "error"
            )
            return redirect("/")

        # Para una entrada, la modalidad también queda
        # vinculada criptográficamente al flujo autorizado.
        if tipo == "entrada":
            if modalidad not in (
                "presencial",
                "teletrabajo",
            ):
                flash(
                    "Debes seleccionar si trabajas presencialmente "
                    "o mediante teletrabajo.",
                    "error"
                )
                return redirect("/")

            if desafio[3] != modalidad:
                flash(
                    "La modalidad seleccionada no coincide "
                    "con la autorización verificada.",
                    "error"
                )
                return redirect("/")

        # ====================================================
        # REGLAS DE NEGOCIO DEL FICHAJE
        # ====================================================

        ultimo_fichaje = conexion.execute("""
            SELECT
                tipo,
                modalidad
            FROM fichajes
            WHERE empleado_id = ?
            ORDER BY id DESC
            LIMIT 1
        """, (
            empleado_id,
        )).fetchone()

        if (
            not ultimo_fichaje
            and tipo == "salida"
        ):
            flash(
                "No puedes registrar una salida "
                "sin una entrada previa.",
                "error"
            )
            return redirect("/")

        if (
            ultimo_fichaje
            and ultimo_fichaje[0] == tipo
        ):
            if tipo == "entrada":
                flash(
                    "Ya existe una entrada abierta "
                    "para este empleado.",
                    "error"
                )
            else:
                flash(
                    "No puedes registrar dos salidas "
                    "consecutivas.",
                    "error"
                )

            return redirect("/")

        if tipo == "salida":
            modalidad = ultimo_fichaje[1]

        # ====================================================
        # CREACIÓN ATÓMICA DEL FICHAJE
        # ====================================================

        ahora = datetime.now()

        fecha = ahora.strftime(
            "%d/%m/%Y"
        )

        hora = ahora.strftime(
            "%H:%M:%S"
        )

        fecha_hora = ahora.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        try:
            conexion.execute(
                "BEGIN IMMEDIATE"
            )

            # Volvemos a comprobar el desafío dentro
            # de la transacción para impedir reutilizaciones.
            desafio_actual = conexion.execute("""
                SELECT
                    usado,
                    verificado,
                    fecha_expiracion
                FROM desafios_fichaje
                WHERE id = ?
            """, (
                desafio[0],
            )).fetchone()

            if not desafio_actual:
                conexion.rollback()

                flash(
                    "La autorización de identidad "
                    "ya no existe.",
                    "error"
                )

                return redirect("/")

            if desafio_actual[0] == 1:
                conexion.rollback()

                flash(
                    "La autorización de identidad "
                    "ya ha sido utilizada.",
                    "error"
                )

                return redirect("/")

            if desafio_actual[1] != 1:
                conexion.rollback()

                flash(
                    "La identidad del empleado "
                    "no está verificada.",
                    "error"
                )

                return redirect("/")

            try:
                expiracion_actual = datetime.strptime(
                    desafio_actual[2],
                    "%Y-%m-%d %H:%M:%S",
                )
            except (
                TypeError,
                ValueError,
            ):
                conexion.rollback()

                flash(
                    "La autorización de identidad "
                    "no es válida.",
                    "error"
                )

                return redirect("/")

            if datetime.now() > expiracion_actual:
                conexion.rollback()

                flash(
                    "La autorización de identidad "
                    "ha caducado.",
                    "error"
                )

                return redirect("/")

            # Consumimos primero el desafío dentro
            # de la misma transacción.
            cursor = conexion.execute("""
                UPDATE desafios_fichaje
                SET
                    usado = 1,
                    fecha_uso = ?
                WHERE id = ?
                AND usado = 0
                AND verificado = 1
            """, (
                fecha_hora,
                desafio[0],
            ))

            if cursor.rowcount != 1:
                conexion.rollback()

                flash(
                    "La autorización de identidad "
                    "ya no puede utilizarse.",
                    "error"
                )

                return redirect("/")

            conexion.execute("""
                INSERT INTO fichajes (
                    empleado_id,
                    tipo,
                    fecha,
                    hora,
                    firma,
                    fecha_hora,
                    modalidad,
                    metodo_autenticacion,
                    origen_fichaje,
                    credencial_verificada
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                empleado_id,
                tipo,
                fecha,
                hora,
                firma,
                fecha_hora,
                modalidad,
                "webauthn",
                desafio[6],
                1,
            ))

            conexion.commit()

        except Exception:
            conexion.rollback()
            raise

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

        if desafio[6] == "terminal":
            empresa_terminal = conexion.execute("""
                SELECT slug
                FROM empresas
                WHERE id = ?
                AND activo = 1
                LIMIT 1
            """, (
                terminal[1],
            )).fetchone()

            if empresa_terminal:
                return redirect(
                    url_for(
                        "fichajes.inicio_empresa",
                        slug=empresa_terminal[0],
                    )
                )

            return redirect("/")

        return redirect("/")

    finally:
        conexion.close()