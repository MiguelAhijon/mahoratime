import sqlite3

from backend.database import conectar_db


def columna_existe(
    conexion,
    tabla,
    columna,
):
    """
    Comprueba si una columna existe
    dentro de una tabla SQLite.
    """

    columnas = conexion.execute(
        f"PRAGMA table_info({tabla})"
    ).fetchall()

    return any(
        informacion[1] == columna
        for informacion in columnas
    )


def crear_tablas_identidad(
    conexion,
):
    """
    Crea las tablas necesarias para el
    sistema de identidad del empleado.

    La operación es idempotente y conserva
    todos los datos existentes.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS
        credenciales_webauthn (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            empleado_id INTEGER NOT NULL,

            credential_id TEXT NOT NULL UNIQUE,

            public_key TEXT NOT NULL,

            sign_count INTEGER NOT NULL DEFAULT 0,

            nombre_dispositivo TEXT,

            fecha_registro TEXT NOT NULL,

            ultimo_uso TEXT,

            activo INTEGER NOT NULL DEFAULT 1,

            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS
        autorizaciones_webauthn (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            empleado_id INTEGER NOT NULL,

            token TEXT NOT NULL UNIQUE,

            fecha_creacion TEXT NOT NULL,

            fecha_expiracion TEXT NOT NULL,

            usado INTEGER NOT NULL DEFAULT 0,

            fecha_uso TEXT,

            challenge TEXT,

            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS
        desafios_fichaje (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            token TEXT NOT NULL UNIQUE,

            empleado_id INTEGER,

            tipo TEXT NOT NULL,

            modalidad TEXT,

            fecha_creacion TEXT NOT NULL,

            fecha_expiracion TEXT NOT NULL,

            usado INTEGER NOT NULL DEFAULT 0,

            fecha_uso TEXT,

            origen TEXT NOT NULL,

            challenge TEXT,

            verificado INTEGER NOT NULL DEFAULT 0,

            fecha_verificacion TEXT,
            
            terminal_id INTEGER,

            credential_id TEXT,

            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
                
            FOREIGN KEY (terminal_id)
                REFERENCES terminales(id)
        )
    """)


def migrar_fichajes_identidad(
    conexion,
):
    """
    Añade a fichajes los campos de trazabilidad
    de identidad que todavía no existan.

    ALTER TABLE solo se ejecuta cuando es
    necesario, por lo que la migración puede
    ejecutarse repetidamente.
    """

    if not columna_existe(
        conexion,
        "fichajes",
        "metodo_autenticacion",
    ):
        conexion.execute("""
            ALTER TABLE fichajes
            ADD COLUMN metodo_autenticacion TEXT
        """)

    if not columna_existe(
        conexion,
        "fichajes",
        "origen_fichaje",
    ):
        conexion.execute("""
            ALTER TABLE fichajes
            ADD COLUMN origen_fichaje TEXT
        """)

    if not columna_existe(
        conexion,
        "fichajes",
        "credencial_verificada",
    ):
        conexion.execute("""
            ALTER TABLE fichajes
            ADD COLUMN credencial_verificada
            INTEGER NOT NULL DEFAULT 0
        """)


def migrar_autorizaciones_webauthn(
    conexion,
):
    """
    Añade los campos necesarios para WebAuthn
    a instalaciones existentes.
    """

    if not columna_existe(
        conexion,
        "autorizaciones_webauthn",
        "challenge",
    ):
        conexion.execute("""
            ALTER TABLE autorizaciones_webauthn
            ADD COLUMN challenge TEXT
        """)


def migrar_desafios_fichaje(
    conexion,
):
    """
    Añade a desafios_fichaje los campos
    necesarios para autenticar un fichaje
    mediante WebAuthn.

    La migración es idempotente y puede
    ejecutarse repetidamente.
    """

    if not columna_existe(
        conexion,
        "desafios_fichaje",
        "challenge",
    ):
        conexion.execute("""
            ALTER TABLE desafios_fichaje
            ADD COLUMN challenge TEXT
        """)

    if not columna_existe(
        conexion,
        "desafios_fichaje",
        "verificado",
    ):
        conexion.execute("""
            ALTER TABLE desafios_fichaje
            ADD COLUMN verificado
            INTEGER NOT NULL DEFAULT 0
        """)

    if not columna_existe(
        conexion,
        "desafios_fichaje",
        "fecha_verificacion",
    ):
        conexion.execute("""
            ALTER TABLE desafios_fichaje
            ADD COLUMN fecha_verificacion TEXT
        """)

    if not columna_existe(
        conexion,
        "desafios_fichaje",
        "terminal_id"
    ):
        conexion.execute("""
            ALTER TABLE desafios_fichaje
            ADD COLUMN terminal_id INTEGER
            REFERENCES terminales(id)
        """)


def inicializar_sistema_identidad():
    """
    Inicializa la estructura de persistencia
    necesaria para el sistema de identidad.

    No elimina ni modifica los fichajes
    existentes.
    """

    conexion = conectar_db()

    try:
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

    except sqlite3.Error:
        conexion.rollback()
        raise

    finally:
        conexion.close()