from pathlib import Path
import sqlite3

from werkzeug.security import generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "control_horario.db"


def crear_tablas(conexion):
    """
    Crea las tablas necesarias si todavía
    no existen.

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
            FOREIGN KEY (empleado_id)
                REFERENCES empleados(id)
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS administradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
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
    Inicializa una base de datos nueva o comprueba
    una base existente sin eliminar información.

    El administrador inicial solo se crea cuando
    se proporcionan usuario y contraseña y todavía
    no existe ningún administrador.
    """

    ruta_db = Path(ruta_db)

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
    Inicialización manual de la base de datos.
    """

    print()
    print("MAIS - Inicialización de base de datos")
    print("-------------------------------------")
    print()
    print(
        f"Base de datos: {DATABASE_PATH}"
    )
    print()

    respuesta = input(
        "¿Deseas comprobar/inicializar "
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


if __name__ == "__main__":
    main()