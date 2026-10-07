from pathlib import Path

from dotenv import load_dotenv


# Ruta raíz del proyecto.
BASE_DIR = Path(__file__).resolve().parent


# Cargar variables privadas desde .env.
load_dotenv(BASE_DIR / ".env")


# Importamos la aplicación después de cargar
# las variables de entorno.
from backend import create_app


app = create_app()


if __name__ == "__main__":

    # El modo debug depende ahora de la
    # configuración seleccionada.
    app.run(
        debug=app.config["DEBUG"]
    )