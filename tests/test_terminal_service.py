import sqlite3

from backend.services.terminal_service import (
    crear_tabla_terminales,
    crear_terminal,
    obtener_o_crear_terminal_inicial,
    obtener_terminal_por_token,
)


def preparar_bd():
    conexion = sqlite3.connect(":memory:")

    conexion.execute(
        "PRAGMA foreign_keys = ON"
    )

    conexion.execute("""
        CREATE TABLE empresas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1
        )
    """)

    crear_tabla_terminales(
        conexion
    )

    return conexion


def crear_empresa(
    conexion,
    nombre="Empresa Test",
    activo=1,
):
    cursor = conexion.execute("""
        INSERT INTO empresas (
            nombre,
            activo
        )
        VALUES (?, ?)
    """, (
        nombre,
        activo,
    ))

    return cursor.lastrowid


def test_crear_terminal_asociado_a_empresa():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    terminal_id, token = crear_terminal(
        conexion,
        empresa_id,
        "Terminal recepción",
    )

    terminal = conexion.execute("""
        SELECT
            id,
            empresa_id,
            nombre,
            token,
            activo
        FROM terminales
        WHERE id = ?
    """, (
        terminal_id,
    )).fetchone()

    conexion.close()

    assert terminal is not None
    assert terminal[0] == terminal_id
    assert terminal[1] == empresa_id
    assert terminal[2] == "Terminal recepción"
    assert terminal[3] == token
    assert terminal[4] == 1
    assert token


def test_tokens_terminal_son_distintos():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    _, token_uno = crear_terminal(
        conexion,
        empresa_id,
        "Terminal 1",
    )

    _, token_dos = crear_terminal(
        conexion,
        empresa_id,
        "Terminal 2",
    )

    conexion.close()

    assert token_uno != token_dos


def test_obtener_terminal_por_token():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    terminal_id, token = crear_terminal(
        conexion,
        empresa_id,
        "Terminal principal",
    )

    terminal = obtener_terminal_por_token(
        conexion,
        token,
    )

    conexion.close()

    assert terminal is not None
    assert terminal[0] == terminal_id
    assert terminal[1] == empresa_id
    assert terminal[2] == "Terminal principal"
    assert terminal[3] == token
    assert terminal[4] == 1


def test_token_inexistente_no_devuelve_terminal():
    conexion = preparar_bd()

    crear_empresa(
        conexion
    )

    terminal = obtener_terminal_por_token(
        conexion,
        "token-que-no-existe",
    )

    conexion.close()

    assert terminal is None


def test_terminal_inactivo_no_es_valido():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    terminal_id, token = crear_terminal(
        conexion,
        empresa_id,
        "Terminal desactivado",
    )

    conexion.execute("""
        UPDATE terminales
        SET activo = 0
        WHERE id = ?
    """, (
        terminal_id,
    ))

    terminal = obtener_terminal_por_token(
        conexion,
        token,
    )

    conexion.close()

    assert terminal is None


def test_terminal_empresa_inactiva_no_es_valido():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    _, token = crear_terminal(
        conexion,
        empresa_id,
        "Terminal empresa inactiva",
    )

    conexion.execute("""
        UPDATE empresas
        SET activo = 0
        WHERE id = ?
    """, (
        empresa_id,
    ))

    terminal = obtener_terminal_por_token(
        conexion,
        token,
    )

    conexion.close()

    assert terminal is None


def test_terminales_de_empresas_distintas_quedan_separados():
    conexion = preparar_bd()

    empresa_uno = crear_empresa(
        conexion,
        "Empresa Uno",
    )

    empresa_dos = crear_empresa(
        conexion,
        "Empresa Dos",
    )

    _, token_uno = crear_terminal(
        conexion,
        empresa_uno,
        "Terminal Empresa Uno",
    )

    _, token_dos = crear_terminal(
        conexion,
        empresa_dos,
        "Terminal Empresa Dos",
    )

    terminal_uno = obtener_terminal_por_token(
        conexion,
        token_uno,
    )

    terminal_dos = obtener_terminal_por_token(
        conexion,
        token_dos,
    )

    conexion.close()

    assert terminal_uno[1] == empresa_uno
    assert terminal_dos[1] == empresa_dos
    assert terminal_uno[1] != terminal_dos[1]
    
def test_crear_terminal_inicial():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    terminal_id, token = (
        obtener_o_crear_terminal_inicial(
            conexion,
            empresa_id,
        )
    )

    terminal = conexion.execute("""
        SELECT
            id,
            empresa_id,
            nombre,
            token,
            activo
        FROM terminales
        WHERE id = ?
    """, (
        terminal_id,
    )).fetchone()

    conexion.close()

    assert terminal is not None
    assert terminal[0] == terminal_id
    assert terminal[1] == empresa_id
    assert terminal[2] == "Terminal principal"
    assert terminal[3] == token
    assert terminal[4] == 1


def test_terminal_inicial_es_idempotente():
    conexion = preparar_bd()

    empresa_id = crear_empresa(
        conexion
    )

    terminal_id_uno, token_uno = (
        obtener_o_crear_terminal_inicial(
            conexion,
            empresa_id,
        )
    )

    terminal_id_dos, token_dos = (
        obtener_o_crear_terminal_inicial(
            conexion,
            empresa_id,
        )
    )

    total = conexion.execute("""
        SELECT COUNT(*)
        FROM terminales
        WHERE empresa_id = ?
        AND nombre = 'Terminal principal'
    """, (
        empresa_id,
    )).fetchone()[0]

    conexion.close()

    assert terminal_id_uno == terminal_id_dos
    assert token_uno == token_dos
    assert total == 1