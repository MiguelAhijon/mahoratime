import sqlite3

from werkzeug.security import check_password_hash

from crear_db import inicializar_base_datos


def obtener_columnas(ruta_db, tabla):
    """
    Devuelve los nombres de las columnas
    de una tabla.
    """

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        resultado = conexion.execute(
            f"PRAGMA table_info({tabla})"
        ).fetchall()

        return [
            fila[1]
            for fila in resultado
        ]

    finally:
        conexion.close()


def test_inicializacion_crea_base_datos(
    tmp_path,
):
    """
    Una instalación nueva debe crear
    físicamente la base de datos.
    """

    ruta_db = (
        tmp_path
        / "nueva.db"
    )

    assert not ruta_db.exists()

    inicializar_base_datos(
        ruta_db
    )

    assert ruta_db.exists()


def test_inicializacion_crea_tablas_necesarias(
    tmp_path,
):
    """
    La base de datos debe contener todas
    las tablas utilizadas por la aplicación.
    """

    ruta_db = (
        tmp_path
        / "tablas.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        tablas = conexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

    finally:
        conexion.close()

    nombres = {
        tabla[0]
        for tabla in tablas
    }

    assert "empleados" in nombres
    assert "fichajes" in nombres
    assert "administradores" in nombres
    assert "correcciones" in nombres


def test_tabla_empleados_tiene_esquema_correcto(
    tmp_path,
):
    ruta_db = (
        tmp_path
        / "empleados.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    columnas = obtener_columnas(
        ruta_db,
        "empleados",
    )

    assert columnas == [
        "id",
        "nombre",
        "activo",
        "empresa_id",
    ]


def test_tabla_fichajes_tiene_esquema_correcto(
    tmp_path,
):
    ruta_db = (
        tmp_path
        / "fichajes.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    columnas = obtener_columnas(
        ruta_db,
        "fichajes",
    )

    assert columnas == [
        "id",
        "empleado_id",
        "tipo",
        "fecha",
        "hora",
        "firma",
        "fecha_hora",
        "modalidad",
        "metodo_autenticacion",
        "origen_fichaje",
        "credencial_verificada",
    ]

def test_tablas_administradores_y_correcciones(
    tmp_path,
):
    ruta_db = (
        tmp_path
        / "administracion.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    assert obtener_columnas(
        ruta_db,
        "administradores",
    ) == [
        "id",
        "usuario",
        "password_hash",
        "empresa_id",
        "email",
    ]

    assert obtener_columnas(
        ruta_db,
        "correcciones",
    ) == [
        "id",
        "fichaje_id",
        "administrador_id",
        "accion",
        "motivo",
        "fecha_correccion",
    ]


def test_empleado_nuevo_esta_activo_por_defecto(
    tmp_path,
):
    """
    El valor por defecto de activo debe
    continuar siendo 1.
    """

    ruta_db = (
        tmp_path
        / "activo.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        conexion.execute("""
            INSERT INTO empleados (
                nombre
            )
            VALUES (?)
        """, (
            "Empleado Test",
        ))

        conexion.commit()

        activo = conexion.execute("""
            SELECT activo
            FROM empleados
            WHERE nombre = ?
        """, (
            "Empleado Test",
        )).fetchone()[0]

    finally:
        conexion.close()

    assert activo == 1


def test_segunda_inicializacion_conserva_datos(
    tmp_path,
):
    """
    Ejecutar el inicializador más de una
    vez no debe eliminar información.
    """

    ruta_db = (
        tmp_path
        / "idempotencia.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        conexion.execute("""
            INSERT INTO empleados (
                nombre
            )
            VALUES (?)
        """, (
            "Empleado Persistente",
        ))

        conexion.commit()

    finally:
        conexion.close()

    inicializar_base_datos(
        ruta_db
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        empleado = conexion.execute("""
            SELECT nombre
            FROM empleados
            WHERE nombre = ?
        """, (
            "Empleado Persistente",
        )).fetchone()

    finally:
        conexion.close()

    assert empleado is not None
    assert empleado[0] == "Empleado Persistente"


def test_administrador_inicial_usa_password_hash(
    tmp_path,
):
    """
    La contraseña inicial nunca debe
    almacenarse en texto plano.
    """

    ruta_db = (
        tmp_path
        / "admin.db"
    )

    password = "PasswordSegura123"

    resultado = inicializar_base_datos(
        ruta_db,
        usuario_admin="admin_inicial",
        password_admin=password,
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        administrador = conexion.execute("""
            SELECT
                usuario,
                password_hash
            FROM administradores
            WHERE usuario = ?
        """, (
            "admin_inicial",
        )).fetchone()

    finally:
        conexion.close()

    assert resultado[
        "administrador_creado"
    ] is True

    assert administrador is not None

    usuario = administrador[0]
    password_hash = administrador[1]

    assert usuario == "admin_inicial"

    assert password_hash != password

    assert check_password_hash(
        password_hash,
        password,
    )


def test_no_crea_segundo_administrador_inicial(
    tmp_path,
):
    """
    Si ya existe un administrador,
    una nueva inicialización no debe
    crear otro automáticamente.
    """

    ruta_db = (
        tmp_path
        / "admin_existente.db"
    )

    primer_resultado = inicializar_base_datos(
        ruta_db,
        usuario_admin="admin_1",
        password_admin="Password123",
    )

    segundo_resultado = inicializar_base_datos(
        ruta_db,
        usuario_admin="admin_2",
        password_admin="OtraPassword123",
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        administradores = conexion.execute("""
            SELECT usuario
            FROM administradores
            ORDER BY id
        """).fetchall()

    finally:
        conexion.close()

    assert primer_resultado[
        "administrador_creado"
    ] is True

    assert segundo_resultado[
        "administrador_creado"
    ] is False

    assert administradores == [
        ("admin_1",)
    ]


def test_claves_foraneas_estan_definidas(
    tmp_path,
):
    """
    El esquema debe mantener las relaciones
    entre las tablas principales.
    """

    ruta_db = (
        tmp_path
        / "foreign_keys.db"
    )

    inicializar_base_datos(
        ruta_db
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        fk_fichajes = conexion.execute(
            "PRAGMA foreign_key_list(fichajes)"
        ).fetchall()

        fk_correcciones = conexion.execute(
            "PRAGMA foreign_key_list(correcciones)"
        ).fetchall()

    finally:
        conexion.close()

    tablas_fichajes = {
        fila[2]
        for fila in fk_fichajes
    }

    tablas_correcciones = {
        fila[2]
        for fila in fk_correcciones
    }

    assert "empleados" in tablas_fichajes

    assert "fichajes" in tablas_correcciones
    assert (
        "administradores"
        in tablas_correcciones
    )