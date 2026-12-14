from pathlib import Path
import sqlite3

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "control_horario.db"

# Cargar las variables de entorno antes de importar
# cualquier módulo perteneciente al paquete backend.
load_dotenv(BASE_DIR / ".env")


from backend.services.identidad_service import (
    crear_tablas_identidad,
    migrar_autorizaciones_webauthn,
    migrar_desafios_fichaje,
    migrar_fichajes_identidad,
)
from backend.services.empresa_service import (
    migrar_multiempresa,
)
from backend.services.plan_service import (
    asegurar_estructura_planes,
)
from backend.services.registro_service import asegurar_estructura_registros
from backend.services.suscripcion_service import asegurar_estructura_suscripciones
from backend.services.empresa_access_service import asegurar_estructura_accesos_empresa
from backend.services.terminal_service import (
    crear_tabla_terminales,
    obtener_o_crear_terminal_inicial,
)
from backend.services.codigos_email_service import asegurar_estructura_codigos
from backend.services.documentos_service import asegurar_estructura_documentos


def crear_tablas(conexion):
    """
    Crea las tablas principales necesarias
    si todavía no existen.

    No elimina ni sobrescribe datos existentes.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS empleados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS fichajes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empleado_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            firma TEXT,
            fecha_hora TEXT,
            modalidad TEXT,
            metodo_autenticacion TEXT,
            origen_fichaje TEXT,
            credencial_verificada
                INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS administradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            empresa_id INTEGER REFERENCES empresas(id),
            email TEXT
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS correcciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fichaje_id INTEGER NOT NULL,
            administrador_id INTEGER NOT NULL,
            accion TEXT NOT NULL,
            motivo TEXT NOT NULL,
            fecha_correccion TEXT NOT NULL,
            FOREIGN KEY (fichaje_id)
                REFERENCES fichajes(id),
            FOREIGN KEY (administrador_id)
                REFERENCES administradores(id)
        )
    """)

    empresa_inicial_id = migrar_multiempresa(
        conexion
    )

    asegurar_estructura_planes(
        conexion
    )

    asegurar_estructura_registros(conexion)
    asegurar_estructura_suscripciones(conexion)
    asegurar_estructura_accesos_empresa(conexion)
    asegurar_estructura_codigos(conexion)
    asegurar_estructura_documentos(conexion)

    crear_tabla_terminales(
        conexion
    )

    obtener_o_crear_terminal_inicial(
        conexion,
        empresa_inicial_id,
    )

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


def crear_administrador_inicial(
    conexion,
    usuario,
    password,
):
    """
    Crea el administrador inicial únicamente
    cuando todavía no existe ningún administrador.
    """

    administrador = conexion.execute("""
        SELECT id
        FROM administradores
        LIMIT 1
    """).fetchone()

    if administrador is not None:
        return False

    password_hash = generate_password_hash(
        password
    )

    conexion.execute("""
        INSERT INTO administradores (
            usuario,
            password_hash
        )
        VALUES (?, ?)
    """, (
        usuario,
        password_hash,
    ))

    return True


def inicializar_base_datos(
    ruta_db=DATABASE_PATH,
    usuario_admin=None,
    password_admin=None,
):
    """
    Inicializa una base de datos nueva o actualiza
    de forma segura una base existente.

    No elimina registros existentes.

    También comprueba la estructura necesaria
    para el sistema de identidad y WebAuthn.

    El administrador inicial solo se crea cuando
    se proporcionan usuario y contraseña y todavía
    no existe ningún administrador.
    """

    ruta_db = Path(
        ruta_db
    )

    ruta_db.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    conexion = sqlite3.connect(
        ruta_db
    )

    try:
        conexion.execute(
            "PRAGMA foreign_keys = ON"
        )

        crear_tablas(
            conexion
        )

        administrador_creado = False

        if (
            usuario_admin
            and password_admin
        ):
            administrador_creado = (
                crear_administrador_inicial(
                    conexion,
                    usuario_admin,
                    password_admin,
                )
            )

        conexion.commit()

        return {
            "ruta": ruta_db,
            "administrador_creado":
                administrador_creado,
        }

    except Exception:
        conexion.rollback()
        raise

    finally:
        conexion.close()


def main():
    """
    Inicialización manual y actualización
    segura de la base de datos.
    """

    print()
    print(
        "MAHORA - Inicialización de base de datos"
    )
    print(
        "---------------------------------------"
    )
    print()

    print(
        f"Base de datos: {DATABASE_PATH}"
    )

    print()

    respuesta = input(
        "¿Deseas comprobar/actualizar "
        "esta base de datos? [s/N]: "
    ).strip().lower()

    if respuesta not in (
        "s",
        "si",
        "sí",
    ):
        print(
            "Operación cancelada."
        )
        return

    resultado = inicializar_base_datos()

    print()
    print(
        "Estructura de base de datos "
        "comprobada correctamente."
    )

    print(
        f"Ruta: {resultado['ruta']}"
    )

    print()

    print(
        "No se han eliminado registros "
        "existentes."
    )

    print(
        "El sistema de identidad está "
        "preparado."
    )


if __name__ == "__main__":
    main()