"""Migración explícita y con respaldo. Ejecutar con Waitress detenido.

Uso: python scripts/migrar_cuentas_multiempresa.py ruta/a/control_horario.db
No ejecutarla contra una base distinta a la que utiliza la aplicación.
"""
import argparse
import sqlite3
from datetime import datetime
from pathlib import Path


def migrar(ruta):
    ruta = Path(ruta).resolve()
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe la base de datos: {ruta}")
    copia = ruta.with_name(ruta.stem + "_antes_multiempresa_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ruta.suffix)
    with sqlite3.connect(str(ruta)) as con, sqlite3.connect(str(copia)) as respaldo:
        con.backup(respaldo)
        respaldo.execute("PRAGMA integrity_check")
    con = sqlite3.connect(str(ruta), timeout=15, isolation_level=None)
    try:
        con.execute("PRAGMA busy_timeout=15000")
        definicion = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='cuentas_empleado'").fetchone()
        if not definicion:
            print("La tabla aún no existe; se creará con el nuevo esquema al iniciar la aplicación.")
            return copia
        indices = con.execute("PRAGMA index_list('cuentas_empleado')").fetchall()
        global_unique = any(row[2] and [x[2] for x in con.execute(f'PRAGMA index_info("{row[1]}")').fetchall()] == ['email'] for row in indices)
        if not global_unique:
            print("El esquema ya permite correos compartidos entre empresas.")
            return copia
        # Las claves externas se deshabilitan solo durante la reconstrucción controlada.
        con.execute("PRAGMA foreign_keys=OFF")
        con.execute("BEGIN IMMEDIATE")
        try:
            con.execute("""CREATE TABLE cuentas_empleado_nueva (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                empleado_id INTEGER NOT NULL UNIQUE,
                empresa_id INTEGER NOT NULL,
                email TEXT NOT NULL COLLATE NOCASE,
                activo INTEGER NOT NULL DEFAULT 1,
                fecha_alta TEXT NOT NULL,
                ultimo_acceso TEXT,
                FOREIGN KEY(empleado_id) REFERENCES empleados(id),
                FOREIGN KEY(empresa_id) REFERENCES empresas(id),
                UNIQUE(empresa_id,email)
            )""")
            con.execute("""INSERT INTO cuentas_empleado_nueva
                (id,empleado_id,empresa_id,email,activo,fecha_alta,ultimo_acceso)
                SELECT id,empleado_id,empresa_id,email,activo,fecha_alta,ultimo_acceso
                FROM cuentas_empleado""")
            con.execute("DROP TABLE cuentas_empleado")
            con.execute("ALTER TABLE cuentas_empleado_nueva RENAME TO cuentas_empleado")
            con.execute("CREATE INDEX IF NOT EXISTS idx_cuentas_empleado_empresa ON cuentas_empleado(empresa_id)")
            fallos = con.execute("PRAGMA foreign_key_check").fetchall()
            if fallos:
                raise RuntimeError(f"Inconsistencias de claves externas: {fallos[:5]}")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        finally:
            con.execute("PRAGMA foreign_keys=ON")
        print("Migración completada; cuentas existentes conservadas.")
        return copia
    finally:
        con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base_de_datos", help="Ruta exacta a la base SQLite usada por MAHORATIME")
    args = parser.parse_args()
    backup = migrar(args.base_de_datos)
    print(f"Respaldo creado en: {backup}")
