from getpass import getpass

from dotenv import load_dotenv

load_dotenv()

from backend.database import conectar_db
from backend.services.empresa_access_service import crear_o_actualizar_acceso_empresa


EMAIL = "acceso@mais.test"


def main():
    password = getpass(f"Contraseña para {EMAIL}: ")
    confirmacion = getpass("Repite la contraseña: ")

    if password != confirmacion:
        raise SystemExit("Las contraseñas no coinciden.")

    conexion = conectar_db()
    try:
        empresa = conexion.execute("""
            SELECT id, nombre, slug
            FROM empresas
            WHERE slug = 'mais'
            LIMIT 1
        """).fetchone()

        if empresa is None:
            raise SystemExit("No existe la empresa con slug 'mais'.")

        crear_o_actualizar_acceso_empresa(
            conexion,
            empresa_id=empresa[0],
            email=EMAIL,
            password=password,
        )
        conexion.commit()

        print()
        print("Acceso de empresa configurado correctamente.")
        print(f"Empresa: {empresa[1]}")
        print(f"Correo: {EMAIL}")
        print("La contraseña no se ha mostrado ni guardado en texto plano.")
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


if __name__ == "__main__":
    main()
