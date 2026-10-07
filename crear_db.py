import sqlite3

# Creamos/conectamos con la base de datos
conexion = sqlite3.connect("control_horario.db")

# Creamos la tabla de empleados si todavía no existe
conexion.execute("""
    CREATE TABLE IF NOT EXISTS empleados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL
    )
""")

# Creamos la tabla donde guardaremos los fichajes
conexion.execute("""
    CREATE TABLE IF NOT EXISTS fichajes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        empleado_id INTEGER NOT NULL,
        tipo TEXT NOT NULL,
        fecha TEXT NOT NULL,
        hora TEXT NOT NULL,
        FOREIGN KEY (empleado_id) REFERENCES empleados(id)
    )
""")

# Añadimos empleados de prueba
conexion.execute(
    "INSERT INTO empleados (nombre) VALUES (?)",
    ("Miguel Ahijón",)
)

conexion.execute(
    "INSERT INTO empleados (nombre) VALUES (?)",
    ("Empleado Prueba",)
)

# Guardamos los cambios y cerramos la conexión
conexion.commit()
conexion.close()

print("Base de datos creada correctamente.")