import logging
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from conftest import (
    ADMIN_TEST_PASSWORD,
    ADMIN_TEST_USUARIO,
)

import backend.services.backup_service as backup_service


# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

def iniciar_sesion(client):
    """
    Inicia sesión con el administrador ficticio
    utilizado durante los tests.
    """

    return client.post(
        "/admin/login",
        data={
            "usuario": ADMIN_TEST_USUARIO,
            "password": ADMIN_TEST_PASSWORD,
        },
    )


def crear_base_compatible(ruta, nombre="Empleado Backup"):
    """
    Crea una base SQLite compatible con el esquema
    mínimo exigido por el servicio de backups.
    """

    conexion = sqlite3.connect(ruta)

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
            modalidad TEXT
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

    conexion.execute("""
        INSERT INTO empleados (
            nombre,
            activo
        )
        VALUES (?, ?)
    """, (
        nombre,
        1,
    ))

    conexion.commit()
    conexion.close()


@pytest.fixture
def entorno_backups(
    tmp_path,
    monkeypatch,
):
    """
    Aísla completamente el servicio de backups.

    DATABASE_PATH y BACKUP_DIR apuntan únicamente
    al directorio temporal creado por pytest.
    """

    ruta_db = (
        tmp_path
        / "control_horario_test.db"
    )

    ruta_backups = (
        tmp_path
        / "backups"
    )

    crear_base_compatible(
        ruta_db,
        nombre="Estado Inicial",
    )

    monkeypatch.setattr(
        backup_service,
        "DATABASE_PATH",
        ruta_db,
    )

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        ruta_backups,
    )

    return {
        "db": ruta_db,
        "backups": ruta_backups,
    }
@pytest.fixture
def entorno_backups_web(
    db_path,
    tmp_path,
    monkeypatch,
):
    """
    Aísla el servicio de backups para las
    pruebas realizadas mediante rutas Flask.

    Utiliza la base de datos temporal que
    ya ha creado pytest para la aplicación.
    """

    ruta_backups = (
        tmp_path
        / "backups_web"
    )

    monkeypatch.setattr(
        backup_service,
        "DATABASE_PATH",
        db_path,
    )

    monkeypatch.setattr(
        backup_service,
        "BACKUP_DIR",
        ruta_backups,
    )

    return {
        "db": db_path,
        "backups": ruta_backups,
    }

def obtener_nombres_empleados(ruta_db):
    """
    Obtiene los empleados almacenados
    en una base SQLite.
    """

    conexion = sqlite3.connect(
        ruta_db
    )

    nombres = [
        fila[0]
        for fila in conexion.execute("""
            SELECT nombre
            FROM empleados
            ORDER BY id
        """).fetchall()
    ]

    conexion.close()

    return nombres


# ==================================================
# INTEGRIDAD
# ==================================================

def test_integridad_base_sqlite_valida(
    tmp_path,
):
    """
    Una base SQLite correcta debe superar
    PRAGMA integrity_check.
    """

    ruta = (
        tmp_path
        / "valida.db"
    )

    crear_base_compatible(
        ruta
    )

    assert (
        backup_service
        .verificar_integridad_backup(ruta)
        is True
    )


def test_integridad_archivo_inexistente(
    tmp_path,
):
    """
    Un archivo inexistente no puede
    considerarse un backup íntegro.
    """

    ruta = (
        tmp_path
        / "no_existe.db"
    )

    assert (
        backup_service
        .verificar_integridad_backup(ruta)
        is False
    )


def test_integridad_archivo_corrupto(
    tmp_path,
):
    """
    Un archivo cualquiera que no sea SQLite
    debe rechazarse.
    """

    ruta = (
        tmp_path
        / "corrupto.db"
    )

    ruta.write_bytes(
        b"esto no es una base sqlite"
    )

    assert (
        backup_service
        .verificar_integridad_backup(ruta)
        is False
    )


# ==================================================
# COMPATIBILIDAD
# ==================================================

def test_backup_compatible(
    tmp_path,
):
    """
    Una BD con todas las tablas y columnas
    necesarias debe ser compatible.
    """

    ruta = (
        tmp_path
        / "compatible.db"
    )

    crear_base_compatible(
        ruta
    )

    valido, mensaje = (
        backup_service
        .verificar_compatibilidad_backup(
            ruta
        )
    )

    assert valido is True

    assert (
        mensaje
        == "El backup es compatible con la aplicación."
    )


def test_backup_inexistente_no_compatible(
    tmp_path,
):
    """
    Una ruta inexistente debe rechazarse.
    """

    ruta = (
        tmp_path
        / "inexistente.db"
    )

    valido, mensaje = (
        backup_service
        .verificar_compatibilidad_backup(
            ruta
        )
    )

    assert valido is False

    assert (
        mensaje
        == "El archivo de backup no existe."
    )


def test_backup_sin_tabla_obligatoria(
    tmp_path,
):
    """
    Una SQLite íntegra pero con esquema
    incompleto no debe aceptarse.
    """

    ruta = (
        tmp_path
        / "incompleta.db"
    )

    conexion = sqlite3.connect(
        ruta
    )

    conexion.execute("""
        CREATE TABLE empleados (
            id INTEGER PRIMARY KEY,
            nombre TEXT,
            activo INTEGER
        )
    """)

    conexion.commit()
    conexion.close()

    valido, mensaje = (
        backup_service
        .verificar_compatibilidad_backup(
            ruta
        )
    )

    assert valido is False

    assert "Falta la tabla obligatoria" in mensaje


def test_backup_sin_columna_obligatoria(
    tmp_path,
):
    """
    Una tabla existente que carezca de una
    columna necesaria debe rechazarse.
    """

    ruta = (
        tmp_path
        / "columna_faltante.db"
    )

    crear_base_compatible(
        ruta
    )

    conexion = sqlite3.connect(
        ruta
    )

    conexion.execute("""
        ALTER TABLE empleados
        RENAME TO empleados_antiguos
    """)

    conexion.execute("""
        CREATE TABLE empleados (
            id INTEGER PRIMARY KEY,
            nombre TEXT NOT NULL
        )
    """)

    conexion.execute("""
        INSERT INTO empleados (
            id,
            nombre
        )
        SELECT
            id,
            nombre
        FROM empleados_antiguos
    """)

    conexion.execute("""
        DROP TABLE empleados_antiguos
    """)

    conexion.commit()
    conexion.close()

    valido, mensaje = (
        backup_service
        .verificar_compatibilidad_backup(
            ruta
        )
    )

    assert valido is False
    assert "activo" in mensaje


# ==================================================
# CREACIÓN DE BACKUPS
# ==================================================

def test_crear_backup_manual(
    entorno_backups,
):
    """
    La copia manual debe crearse dentro
    del directorio temporal de backups.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    assert ruta.exists()
    assert ruta.is_file()

    assert (
        ruta.parent
        == entorno_backups["backups"]
    )

    assert (
        "control_horario_manual_"
        in ruta.name
    )

    valido, _ = (
        backup_service
        .verificar_compatibilidad_backup(
            ruta
        )
    )

    assert valido is True


def test_crear_backup_automatico(
    entorno_backups,
):
    """
    Debe poder crearse una copia
    de tipo automático.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="automatico"
        )
    )

    assert ruta.exists()

    assert (
        "control_horario_automatico_"
        in ruta.name
    )


def test_crear_backup_emergencia(
    entorno_backups,
):
    """
    Debe poder crearse una copia
    de emergencia.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="emergencia"
        )
    )

    assert ruta.exists()

    assert (
        "control_horario_emergencia_"
        in ruta.name
    )


def test_rechaza_tipo_backup_invalido(
    entorno_backups,
):
    """
    No deben aceptarse tipos arbitrarios.
    """

    with pytest.raises(
        ValueError
    ):
        backup_service.crear_backup(
            tipo="inventado"
        )


def test_backup_conserva_datos(
    entorno_backups,
):
    """
    La copia creada debe contener los
    mismos datos que la base de origen.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    assert obtener_nombres_empleados(
        ruta
    ) == [
        "Estado Inicial"
    ]


# ==================================================
# LISTADO
# ==================================================

def test_listar_backups_vacio(
    entorno_backups,
):
    """
    Si todavía no existe la carpeta,
    debe devolverse una lista vacía.
    """

    assert (
        backup_service.listar_backups()
        == []
    )


def test_listar_backups_disponibles(
    entorno_backups,
):
    """
    Las copias creadas deben aparecer
    en el listado.
    """

    backup_service.crear_backup(
        tipo="manual"
    )

    backup_service.crear_backup(
        tipo="emergencia"
    )

    copias = (
        backup_service.listar_backups()
    )

    assert len(copias) == 2

    assert all(
        ruta.exists()
        for ruta in copias
    )


def test_listar_backups_mas_reciente_primero(
    entorno_backups,
):
    """
    El listado debe estar ordenado por
    fecha de modificación descendente.
    """

    ruta_1 = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    ruta_2 = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    ahora = datetime.now().timestamp()

    os.utime(
        ruta_1,
        (
            ahora - 100,
            ahora - 100,
        ),
    )

    os.utime(
        ruta_2,
        (
            ahora,
            ahora,
        ),
    )

    copias = (
        backup_service.listar_backups()
    )

    assert copias[0] == ruta_2
    assert copias[1] == ruta_1


# ==================================================
# BACKUP AUTOMÁTICO DIARIO
# ==================================================

def test_no_existe_backup_automatico_inicialmente(
    entorno_backups,
):
    """
    Antes de crear copias automáticas
    no debe detectarse ninguna.
    """

    assert (
        backup_service
        .existe_backup_automatico_hoy()
        is False
    )


def test_detecta_backup_automatico_de_hoy(
    entorno_backups,
):
    """
    Una copia automática creada hoy
    debe detectarse.
    """

    backup_service.crear_backup(
        tipo="automatico"
    )

    assert (
        backup_service
        .existe_backup_automatico_hoy()
        is True
    )


def test_backup_automatico_solo_crea_uno_por_dia(
    entorno_backups,
):
    """
    Ejecutar dos veces el proceso automático
    no debe generar dos copias del mismo día.
    """

    resultado_1 = (
        backup_service
        .ejecutar_backup_automatico()
    )

    resultado_2 = (
        backup_service
        .ejecutar_backup_automatico()
    )

    assert (
        resultado_1["backup_creado"]
        is not None
    )

    assert (
        resultado_2["backup_creado"]
        is None
    )

    copias = (
        backup_service.listar_backups()
    )

    automaticas = [
        ruta
        for ruta in copias
        if "_automatico_" in ruta.name
    ]

    assert len(automaticas) == 1


# ==================================================
# RETENCIÓN
# ==================================================

def test_limpia_backup_automatico_antiguo(
    entorno_backups,
):
    """
    Una copia automática más antigua que
    el periodo de conservación debe borrarse.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="automatico"
        )
    )

    fecha_antigua = (
        datetime.now()
        - timedelta(days=40)
    ).timestamp()

    os.utime(
        ruta,
        (
            fecha_antigua,
            fecha_antigua,
        ),
    )

    eliminados = (
        backup_service
        .limpiar_backups_automaticos(
            dias_conservacion=30
        )
    )

    assert eliminados == 1
    assert not ruta.exists()


def test_no_elimina_backup_automatico_reciente(
    entorno_backups,
):
    """
    Una copia automática reciente
    debe conservarse.
    """

    ruta = (
        backup_service.crear_backup(
            tipo="automatico"
        )
    )

    eliminados = (
        backup_service
        .limpiar_backups_automaticos(
            dias_conservacion=30
        )
    )

    assert eliminados == 0
    assert ruta.exists()


def test_limpieza_no_elimina_manual_ni_emergencia(
    entorno_backups,
):
    """
    La política de retención automática no debe
    eliminar copias manuales ni de emergencia.
    """

    manual = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    emergencia = (
        backup_service.crear_backup(
            tipo="emergencia"
        )
    )

    fecha_antigua = (
        datetime.now()
        - timedelta(days=100)
    ).timestamp()

    for ruta in (
        manual,
        emergencia,
    ):
        os.utime(
            ruta,
            (
                fecha_antigua,
                fecha_antigua,
            ),
        )

    eliminados = (
        backup_service
        .limpiar_backups_automaticos(
            dias_conservacion=30
        )
    )

    assert eliminados == 0
    assert manual.exists()
    assert emergencia.exists()


# ==================================================
# RESTAURACIÓN
# ==================================================

def test_restaurar_backup_recupera_datos(
    entorno_backups,
):
    """
    Prueba real de restauración sobre la
    base temporal, nunca sobre producción.
    """

    ruta_db = entorno_backups["db"]

    # Estado que queremos conservar.
    backup = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    # Modificamos deliberadamente
    # la base activa temporal.
    conexion = sqlite3.connect(
        ruta_db
    )

    conexion.execute("""
        INSERT INTO empleados (
            nombre,
            activo
        )
        VALUES (?, ?)
    """, (
        "Empleado Posterior",
        1,
    ))

    conexion.commit()
    conexion.close()

    assert obtener_nombres_empleados(
        ruta_db
    ) == [
        "Estado Inicial",
        "Empleado Posterior",
    ]

    # Restauramos el estado anterior.
    resultado = (
        backup_service.restaurar_backup(
            backup
        )
    )

    assert resultado["restaurado"] is True

    # El empleado añadido después del backup
    # debe haber desaparecido.
    assert obtener_nombres_empleados(
        ruta_db
    ) == [
        "Estado Inicial"
    ]


def test_restauracion_crea_backup_emergencia(
    entorno_backups,
):
    """
    Antes de restaurar debe guardarse
    automáticamente el estado actual.
    """

    backup = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    resultado = (
        backup_service.restaurar_backup(
            backup
        )
    )

    emergencia = (
        resultado["backup_emergencia"]
    )

    assert emergencia.exists()

    assert (
        "_emergencia_"
        in emergencia.name
    )

    valido, _ = (
        backup_service
        .verificar_compatibilidad_backup(
            emergencia
        )
    )

    assert valido is True


def test_rechaza_restaurar_backup_incompatible(
    entorno_backups,
):
    """
    Una base incompatible nunca debe
    sustituir la base activa.
    """

    ruta_incompatible = (
        entorno_backups["backups"]
        / "control_horario_manual_invalido.db"
    )

    ruta_incompatible.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    conexion = sqlite3.connect(
        ruta_incompatible
    )

    conexion.execute("""
        CREATE TABLE tabla_incorrecta (
            id INTEGER PRIMARY KEY
        )
    """)

    conexion.commit()
    conexion.close()

    with pytest.raises(
        ValueError
    ):
        backup_service.restaurar_backup(
            ruta_incompatible
        )

    # La base activa temporal debe
    # continuar intacta.
    assert obtener_nombres_empleados(
        entorno_backups["db"]
    ) == [
        "Estado Inicial"
    ]


def test_rechaza_restaurar_bd_activa(
    entorno_backups,
):
    """
    La propia base activa no puede utilizarse
    como archivo de restauración.
    """

    with pytest.raises(
        ValueError
    ):
        backup_service.restaurar_backup(
            entorno_backups["db"]
        )


# ==================================================
# RUTAS WEB
# ==================================================

def test_panel_backups_requiere_admin(
    client,
):
    """
    Sin una sesión administrativa no debe
    poder accederse a la gestión de backups.
    """

    respuesta = client.get(
        "/admin/backups",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_crear_backup_requiere_admin(
    client,
):
    """
    Sin una sesión administrativa no debe
    poder solicitarse un backup manual.
    """

    respuesta = client.post(
        "/admin/backups/crear",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_restaurar_backup_requiere_admin(
    client,
):
    """
    Sin una sesión administrativa no debe
    poder solicitarse una restauración.
    """

    respuesta = client.post(
        "/admin/backups/restaurar",
        data={
            "backup": "copia.db",
        },
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert "/admin/login" in respuesta.headers[
        "Location"
    ]


def test_admin_empresa_no_accede_panel_backups(
    client,
):
    """
    Un administrador de empresa no puede
    acceder al panel global de backups.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.get(
        "/admin/backups",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert respuesta.headers[
        "Location"
    ].endswith(
        "/admin"
    )


def test_admin_empresa_no_crea_backup_manual(
    client,
    entorno_backups_web,
):
    """
    Un administrador de empresa no puede
    crear una copia global de MAHORA.
    """

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/backups/crear",
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert respuesta.headers[
        "Location"
    ].endswith(
        "/admin"
    )

    assert (
        backup_service.listar_backups()
        == []
    )


def test_admin_empresa_no_restaura_backup(
    client,
    entorno_backups_web,
):
    """
    Un administrador de empresa no puede
    restaurar la base de datos global.
    """

    backup = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/backups/restaurar",
        data={
            "backup": backup.name,
        },
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert respuesta.headers[
        "Location"
    ].endswith(
        "/admin"
    )


def test_admin_empresa_no_restaura_aunque_conozca_backup(
    client,
    entorno_backups_web,
):
    """
    Conocer el nombre exacto de una copia
    no concede permiso para restaurarla.
    """

    backup = (
        backup_service.crear_backup(
            tipo="manual"
        )
    )

    assert backup.exists()

    iniciar_sesion(
        client
    )

    respuesta = client.post(
        "/admin/backups/restaurar",
        data={
            "backup": backup.name,
        },
        follow_redirects=False,
    )

    assert respuesta.status_code == 302

    assert respuesta.headers[
        "Location"
    ].endswith(
        "/admin"
    )


# ==================================================
# LOGGING DE SEGURIDAD
# ==================================================

def test_acceso_backups_admin_empresa_genera_warning(
    client,
    caplog,
):
    """
    Un intento de acceso a backups globales
    desde una empresa debe quedar registrado.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):

        respuesta = client.get(
            "/admin/backups",
            follow_redirects=False,
        )

    assert respuesta.status_code == 302

    assert (
        "Intento de acceso a backups globales "
        "desde una cuenta de administrador "
        "de empresa."
        in caplog.text
    )


def test_creacion_backup_admin_empresa_genera_warning(
    client,
    caplog,
):
    """
    Intentar crear un backup global desde
    una empresa debe generar una advertencia.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):

        respuesta = client.post(
            "/admin/backups/crear",
            follow_redirects=False,
        )

    assert respuesta.status_code == 302

    assert (
        "Intento de acceso a backups globales "
        "desde una cuenta de administrador "
        "de empresa."
        in caplog.text
    )


def test_restauracion_admin_empresa_genera_warning(
    client,
    caplog,
):
    """
    Intentar restaurar la base global desde
    una empresa debe generar una advertencia.
    """

    iniciar_sesion(
        client
    )

    caplog.clear()

    with caplog.at_level(
        logging.WARNING,
        logger="backend",
    ):

        respuesta = client.post(
            "/admin/backups/restaurar",
            data={
                "backup": "cualquier_backup.db",
            },
            follow_redirects=False,
        )

    assert respuesta.status_code == 302

    assert (
        "Intento de acceso a backups globales "
        "desde una cuenta de administrador "
        "de empresa."
        in caplog.text
    )
 