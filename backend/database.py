from pathlib import Path
import sqlite3


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "control_horario.db"


def conectar_db():
    """Abre una conexión con la base de datos SQLite del proyecto."""
    return sqlite3.connect(DATABASE_PATH)
