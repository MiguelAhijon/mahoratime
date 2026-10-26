import sys
from pathlib import Path
import sqlite3

import pytest
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash


# --------------------------------------------------
# RUTA RAÍZ DEL PROYECTO
# --------------------------------------------------

BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

if str(BASE_DIR) not in sys.path:
    sys.path.insert(
        0,
        str(BASE_DIR)
    )

load_dotenv(
    BASE_DIR / ".env"
)


from backend import create_app
from backend.services.empresa_service import (
    migrar_multiempresa,
)
from backend.services.terminal_service import (
    crear_tabla_terminales,
    obtener_o_crear_terminal_inicial,
)
from backend.services.identidad_service import (
    crear_tablas_identidad,
    migrar_autorizaciones_webauthn,
    migrar_desafios_fichaje,
    migrar_fichajes_identidad,
)


# --------------------------------------------------
# DATOS FICTICIOS DE TEST
# --------------------------------------------------

ADMIN_TEST_USUARIO = "admin_test"
ADMIN_TEST_EMAIL = "admin@mais.test"
ADMIN_TEST_PASSWORD = "Password123"


# --------------------------------------------------
# APLICACIÓN DE PRUEBAS
# --------------------------------------------------

@pytest.fixture
def app(tmp_path):
    """
    Crea una aplicación Flask aislada para cada test.

    Cada prueba utiliza su propia base de datos temporal,
    por lo que nunca se modifica control_horario.db.
    """

    ruta_db_test = (
        tmp_path
        / "control_horario_test.db"
    )

    app = create_app(
        testing=True
    )

    # Los tests WebAuthn deben ser independientes del dominio
    # configurado en el .env para desarrollo o producción.
    app.config["WEBAUTHN_RP_ID"] = "localhost"
    app.config["WEBAUTHN_RP_NAME"] = "MAHORATIME"
    app.config["WEBAUTHN_ORIGIN"] = "http://localhost:5000"
    app.config["PUBLIC_BASE_URL"] = "http://localhost:5000"

    app.config[
        "DATABASE_PATH"
    ] = ruta_db_test

    crear_base_datos_test(
        ruta_db_test
    )

    yield app


# --------------------------------------------------
# CLIENTE HTTP DE PRUEBAS
# --------------------------------------------------

@pytest.fixture
def client(app):
    """
    Proporciona el cliente HTTP de Flask.
    """

    cliente = app.test_client()

    # El login administrativo actual de MAHORATIME siempre parte de
    # un terminal de empresa previamente autorizado. Los tests
    # reproducen ese contexto para validar el flujo real.
    conexion = sqlite3.connect(app.config["DATABASE_PATH"])
    terminal = conexion.execute(
        "SELECT id, empresa_id FROM terminales ORDER BY id LIMIT 1"
    ).fetchone()
    conexion.close()

    if terminal:
        with cliente.session_transaction() as sesion:
            sesion["terminal_id"] = terminal[0]
            sesion["terminal_empresa_id"] = terminal[1]

    return cliente


# --------------------------------------------------
# RUTA DE LA BD TEMPORAL
# --------------------------------------------------

@pytest.fixture
def db_path(app):
    """
    Devuelve la ruta de la base de datos
    temporal utilizada por el test.
    """

    return Path(
        app.config["DATABASE_PATH"]
    )


# --------------------------------------------------
# CREACIÓN DE LA BD DE TEST
# --------------------------------------------------

def crear_base_datos_test(ruta_db):
    """
    Crea una base de datos temporal con
    el esquema necesario para los tests.

    La base de datos de pruebas utiliza también
    la arquitectura multiempresa de MAHORATIME.
    """

    conexion = sqlite3.connect(
        ruta_db
    )

    conexion.execute(
        "PRAGMA foreign_keys = ON"
    )

    # ----------------------------------------------
    # TABLAS PRINCIPALES
    # ----------------------------------------------

    conexion.execute("""
        CREATE TABLE empleados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1
        )
    """)

    conexion.execute("""
        CREATE TABLE fichajes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empleado_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            firma TEXT,
            fecha_hora TEXT,
            modalidad TEXT,
            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
        )
    """)

    conexion.execute("""
        CREATE TABLE administradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    conexion.execute("""
        CREATE TABLE correcciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fichaje_id INTEGER NOT NULL,
            administrador_id INTEGER NOT NULL,
            accion TEXT NOT NULL,
            motivo TEXT NOT NULL,
            fecha_correccion TEXT NOT NULL
        )
    """)

    # ----------------------------------------------
    # ARQUITECTURA MULTIEMPRESA
    # ----------------------------------------------

    empresa_id = migrar_multiempresa(
        conexion
    )

    crear_tabla_terminales(
        conexion
    )

    obtener_o_crear_terminal_inicial(
        conexion,
        empresa_id,
    )

    # ----------------------------------------------
    # EMPLEADOS FICTICIOS
    # ----------------------------------------------

    conexion.execute("""
        INSERT INTO empleados (
            nombre,
            activo,
            empresa_id
        )
        VALUES (?, ?, ?)
    """, (
        "Empleado Test",
        1,
        empresa_id,
    ))

    conexion.execute("""
        INSERT INTO empleados (
            nombre,
            activo,
            empresa_id
        )
        VALUES (?, ?, ?)
    """, (
        "Empleado Inactivo",
        0,
        empresa_id,
    ))

    # ----------------------------------------------
    # ADMINISTRADOR FICTICIO
    # ----------------------------------------------

    password_hash = generate_password_hash(
        ADMIN_TEST_PASSWORD
    )

    conexion.execute("""
        INSERT INTO administradores (
            usuario,
            email,
            password_hash,
            empresa_id
        )
        VALUES (?, ?, ?, ?)
    """, (
        ADMIN_TEST_USUARIO,
        ADMIN_TEST_EMAIL,
        password_hash,
        empresa_id,
    ))

    # ----------------------------------------------
    # SISTEMA DE IDENTIDAD
    # ----------------------------------------------

    crear_tablas_identidad(
        conexion
    )

    migrar_fichajes_identidad(
        conexion
    )

    migrar_autorizaciones_webauthn(
        conexion
    )

    migrar_desafios_fichaje(
        conexion
    )

    conexion.commit()
    conexion.close()