"""Pruebas unitarias aisladas del servicio multiempresa (no usan BD de producción)."""
import sqlite3

import pytest

from backend.services.empleado_cuenta_service import (
    guardar_cuenta_empleado,
    listar_cuentas_por_email,
    obtener_cuenta_por_email,
)


@pytest.fixture
def con():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE empresas(id INTEGER PRIMARY KEY, nombre TEXT, nombre_comercial TEXT, slug TEXT, activo INTEGER);
        CREATE TABLE empleados(id INTEGER PRIMARY KEY, empresa_id INTEGER, nombre TEXT, activo INTEGER);
        CREATE TABLE administradores(id INTEGER PRIMARY KEY, email TEXT);
        INSERT INTO empresas VALUES(1,'Empresa Uno','Empresa Uno','uno',1),(2,'Empresa Dos','Empresa Dos','dos',1);
        INSERT INTO empleados VALUES(1,1,'Ana',1),(2,2,'Ana',1),(3,1,'Luis',1);
    """)
    yield db
    db.close()


def test_mismo_correo_en_empresas_distintas(con):
    guardar_cuenta_empleado(con, 1, 1, "ana@example.com")
    guardar_cuenta_empleado(con, 2, 2, "ANA@example.com")
    cuentas = listar_cuentas_por_email(con, "ana@example.com")
    assert len(cuentas) == 2
    assert {c[2] for c in cuentas} == {1, 2}
    assert obtener_cuenta_por_email(con, "ana@example.com") is None  # ambiguo sin empresa
    assert obtener_cuenta_por_email(con, "ana@example.com", 2)[1] == 2


def test_no_permite_dos_empleados_misma_empresa_y_correo(con):
    guardar_cuenta_empleado(con, 1, 1, "ana@example.com")
    with pytest.raises(ValueError):
        guardar_cuenta_empleado(con, 3, 1, "ana@example.com")


def test_empresa_inactiva_no_aparece(con):
    guardar_cuenta_empleado(con, 1, 1, "ana@example.com")
    con.execute("UPDATE empresas SET activo=0 WHERE id=1")
    assert listar_cuentas_por_email(con, "ana@example.com") == []
