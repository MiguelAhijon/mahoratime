from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

from backend.database import DATABASE_PATH


# ---------------------------------------------------------
# RUTAS
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent.parent

BACKUP_DIR = BASE_DIR / "backups"


# ---------------------------------------------------------
# ESQUEMA MÍNIMO DE LA APLICACIÓN
# ---------------------------------------------------------

ESQUEMA_REQUERIDO = {
    "empleados": {
        "id",
        "nombre",
        "activo",
    },
    "fichajes": {
        "id",
        "empleado_id",
        "tipo",
        "fecha",
        "hora",
        "firma",
        "fecha_hora",
        "modalidad",
    },
    "administradores": {
        "id",
        "usuario",
        "password_hash",
    },
    "correcciones": {
        "id",
        "fichaje_id",
        "administrador_id",
        "accion",
        "motivo",
        "fecha_correccion",
    },
}


# ---------------------------------------------------------
# COMPROBAR INTEGRIDAD
# ---------------------------------------------------------

def verificar_integridad_backup(ruta_backup):
    """
    Comprueba que una base de datos SQLite
    sea íntegra.
    """

    ruta_backup = Path(ruta_backup)

    if not ruta_backup.exists():
        return False

    if not ruta_backup.is_file():
        return False

    conexion = None

    try:
        conexion = sqlite3.connect(ruta_backup)

        resultado = conexion.execute(
            "PRAGMA integrity_check;"
        ).fetchone()

        return (
            resultado is not None
            and resultado[0] == "ok"
        )

    except sqlite3.Error:
        return False

    finally:
        if conexion is not None:
            conexion.close()


# ---------------------------------------------------------
# COMPROBAR COMPATIBILIDAD
# ---------------------------------------------------------

def verificar_compatibilidad_backup(ruta_backup):
    """
    Comprueba que una base de datos contiene
    las tablas y columnas necesarias para
    funcionar con esta aplicación.

    Devuelve:
    (True, mensaje) si es compatible.
    (False, mensaje) si no lo es.
    """

    ruta_backup = Path(ruta_backup)

    if not ruta_backup.exists():
        return (
            False,
            "El archivo de backup no existe."
        )

    if not ruta_backup.is_file():
        return (
            False,
            "La ruta indicada no corresponde a un archivo."
        )

    if not verificar_integridad_backup(
        ruta_backup
    ):
        return (
            False,
            "El archivo no es una base de datos SQLite íntegra."
        )

    conexion = None

    try:
        conexion = sqlite3.connect(
            ruta_backup
        )

        tablas_existentes = {
            fila[0]
            for fila in conexion.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        for tabla, columnas_requeridas in (
            ESQUEMA_REQUERIDO.items()
        ):

            if tabla not in tablas_existentes:
                return (
                    False,
                    f"Falta la tabla obligatoria: {tabla}."
                )

            columnas_existentes = {
                fila[1]
                for fila in conexion.execute(
                    f"PRAGMA table_info({tabla})"
                ).fetchall()
            }

            columnas_faltantes = (
                columnas_requeridas
                - columnas_existentes
            )

            if columnas_faltantes:

                faltantes_texto = ", ".join(
                    sorted(columnas_faltantes)
                )

                return (
                    False,
                    f"La tabla '{tabla}' no contiene "
                    f"las columnas necesarias: "
                    f"{faltantes_texto}."
                )

        return (
            True,
            "El backup es compatible con la aplicación."
        )

    except sqlite3.Error as error:

        return (
            False,
            f"Error al analizar el backup: {error}"
        )

    finally:

        if conexion is not None:
            conexion.close()


# ---------------------------------------------------------
# CREAR BACKUP
# ---------------------------------------------------------

def crear_backup(tipo="manual"):
    """
    Crea una copia segura de la base de datos.

    Tipos permitidos:
    - manual
    - automatico
    - emergencia
    """

    tipos_permitidos = {
        "manual",
        "automatico",
        "emergencia",
    }

    if tipo not in tipos_permitidos:
        raise ValueError(
            "El tipo de backup debe ser "
            "'manual', 'automatico' o 'emergencia'."
        )

    BACKUP_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    ahora = datetime.now()

    nombre_backup = (
        f"control_horario_"
        f"{tipo}_"
        f"{ahora.strftime('%Y-%m-%d_%H-%M-%S-%f')}"
        f".db"
    )

    ruta_backup = (
        BACKUP_DIR
        / nombre_backup
    )

    conexion_origen = None
    conexion_destino = None

    try:

        conexion_origen = sqlite3.connect(
            DATABASE_PATH
        )

        conexion_destino = sqlite3.connect(
            ruta_backup
        )

        conexion_origen.backup(
            conexion_destino
        )

        conexion_destino.commit()

    except Exception:

        if ruta_backup.exists():
            ruta_backup.unlink()

        raise

    finally:

        if conexion_destino is not None:
            conexion_destino.close()

        if conexion_origen is not None:
            conexion_origen.close()

    compatible, mensaje = (
        verificar_compatibilidad_backup(
            ruta_backup
        )
    )

    if not compatible:

        if ruta_backup.exists():
            ruta_backup.unlink()

        raise RuntimeError(
            "La copia creada no ha superado "
            f"la validación: {mensaje}"
        )

    return ruta_backup


# ---------------------------------------------------------
# LISTAR BACKUPS
# ---------------------------------------------------------

def listar_backups():
    """
    Devuelve las copias disponibles ordenadas
    desde la más reciente.
    """

    if not BACKUP_DIR.exists():
        return []

    backups = list(
        BACKUP_DIR.glob(
            "control_horario_*.db"
        )
    )

    backups.sort(
        key=lambda ruta: ruta.stat().st_mtime,
        reverse=True
    )

    return backups


# ---------------------------------------------------------
# COMPROBAR BACKUP AUTOMÁTICO DEL DÍA
# ---------------------------------------------------------

def existe_backup_automatico_hoy():
    """
    Comprueba si ya existe una copia automática
    correspondiente al día actual.
    """

    if not BACKUP_DIR.exists():
        return False

    fecha_hoy = datetime.now().strftime(
        "%Y-%m-%d"
    )

    patron = (
        f"control_horario_automatico_"
        f"{fecha_hoy}_*.db"
    )

    return any(
        BACKUP_DIR.glob(patron)
    )


# ---------------------------------------------------------
# LIMPIEZA DE BACKUPS AUTOMÁTICOS
# ---------------------------------------------------------

def limpiar_backups_automaticos(
    dias_conservacion=30
):
    """
    Elimina únicamente backups automáticos
    más antiguos que el periodo indicado.

    No elimina copias manuales ni de emergencia.
    """

    if not BACKUP_DIR.exists():
        return 0

    limite = (
        datetime.now()
        - timedelta(
            days=dias_conservacion
        )
    )

    eliminados = 0

    backups_automaticos = (
        BACKUP_DIR.glob(
            "control_horario_automatico_*.db"
        )
    )

    for ruta_backup in backups_automaticos:

        fecha_modificacion = (
            datetime.fromtimestamp(
                ruta_backup.stat().st_mtime
            )
        )

        if fecha_modificacion < limite:

            ruta_backup.unlink()

            eliminados += 1

    return eliminados


# ---------------------------------------------------------
# BACKUP AUTOMÁTICO DIARIO
# ---------------------------------------------------------

def ejecutar_backup_automatico():
    """
    Crea un backup automático si todavía
    no existe uno del día actual.

    Después aplica la política de conservación.
    """

    backup_creado = None

    if not existe_backup_automatico_hoy():

        backup_creado = crear_backup(
            tipo="automatico"
        )

    eliminados = (
        limpiar_backups_automaticos(
            dias_conservacion=30
        )
    )

    return {
        "backup_creado": backup_creado,
        "backups_eliminados": eliminados,
    }


# ---------------------------------------------------------
# COPIAR UNA BASE SQLITE SOBRE OTRA
# ---------------------------------------------------------

def _copiar_base_sqlite(
    ruta_origen,
    ruta_destino
):
    """
    Copia una base SQLite sobre otra utilizando
    la API de backup de SQLite.

    Es una función interna del servicio.
    """

    conexion_origen = None
    conexion_destino = None

    try:

        conexion_origen = sqlite3.connect(
            ruta_origen
        )

        conexion_destino = sqlite3.connect(
            ruta_destino
        )

        conexion_origen.backup(
            conexion_destino
        )

        conexion_destino.commit()

    finally:

        if conexion_destino is not None:
            conexion_destino.close()

        if conexion_origen is not None:
            conexion_origen.close()


# ---------------------------------------------------------
# RESTAURAR BACKUP
# ---------------------------------------------------------

def restaurar_backup(ruta_backup):
    """
    Restaura una copia de seguridad sobre
    la base de datos activa.

    Antes de restaurar:

    1. Valida el backup seleccionado.
    2. Crea una copia de emergencia de la BD actual.

    Después:

    3. Restaura el backup.
    4. Comprueba la base restaurada.
    5. Si algo falla, recupera automáticamente
       la copia de emergencia.
    """

    ruta_backup = Path(ruta_backup).resolve()

    # -----------------------------------------------------
    # 1. VALIDAR EL BACKUP SELECCIONADO
    # -----------------------------------------------------

    compatible, mensaje = (
        verificar_compatibilidad_backup(
            ruta_backup
        )
    )

    if not compatible:
        raise ValueError(
            "No se puede restaurar esta copia: "
            f"{mensaje}"
        )

    # -----------------------------------------------------
    # 2. EVITAR RESTAURAR LA BD ACTIVA SOBRE SÍ MISMA
    # -----------------------------------------------------

    if (
        ruta_backup
        == Path(DATABASE_PATH).resolve()
    ):
        raise ValueError(
            "No se puede utilizar la base de datos "
            "activa como archivo de restauración."
        )

    # -----------------------------------------------------
    # 3. CREAR COPIA DE EMERGENCIA
    # -----------------------------------------------------

    backup_emergencia = crear_backup(
        tipo="emergencia"
    )

    try:

        # -------------------------------------------------
        # 4. RESTAURAR EL BACKUP SELECCIONADO
        # -------------------------------------------------

        _copiar_base_sqlite(
            ruta_backup,
            DATABASE_PATH
        )

        # -------------------------------------------------
        # 5. VALIDAR LA BASE RESTAURADA
        # -------------------------------------------------

        compatible_restaurada, mensaje_restaurada = (
            verificar_compatibilidad_backup(
                DATABASE_PATH
            )
        )

        if not compatible_restaurada:
            raise RuntimeError(
                "La base restaurada no ha superado "
                "la validación: "
                f"{mensaje_restaurada}"
            )

    except Exception as error_restauracion:

        # -------------------------------------------------
        # 6. RECUPERACIÓN AUTOMÁTICA
        # -------------------------------------------------

        try:

            _copiar_base_sqlite(
                backup_emergencia,
                DATABASE_PATH
            )

            recuperada, mensaje_recuperacion = (
                verificar_compatibilidad_backup(
                    DATABASE_PATH
                )
            )

            if not recuperada:
                raise RuntimeError(
                    mensaje_recuperacion
                )

        except Exception as error_recuperacion:

            raise RuntimeError(
                "La restauración ha fallado y también "
                "ha fallado la recuperación automática. "
                f"Error de restauración: "
                f"{error_restauracion}. "
                f"Error de recuperación: "
                f"{error_recuperacion}."
            ) from error_recuperacion

        raise RuntimeError(
            "La restauración no pudo completarse. "
            "La base de datos anterior ha sido "
            "recuperada automáticamente desde "
            "la copia de emergencia. "
            f"Error original: {error_restauracion}"
        ) from error_restauracion

    return {
        "restaurado": True,
        "backup_restaurado": ruta_backup,
        "backup_emergencia": backup_emergencia,
    }