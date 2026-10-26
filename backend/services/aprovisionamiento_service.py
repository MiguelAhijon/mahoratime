from datetime import datetime, timezone
from backend.services.empresa_service import _generar_slug_unico
from backend.services.empresa_access_service import asegurar_estructura_accesos_empresa
from backend.services.terminal_service import crear_tabla_terminales, obtener_o_crear_terminal_inicial
from backend.services.suscripcion_service import crear_suscripcion, asegurar_estructura_suscripciones
from backend.services.registro_service import asegurar_estructura_registros


def aprovisionar_registro_pagado(conexion, registro_id, proveedor_pago="manual", referencia_proveedor=None):
    """Activa una empresa únicamente tras correo verificado y pago confirmado."""
    asegurar_estructura_registros(conexion)
    asegurar_estructura_suscripciones(conexion)
    asegurar_estructura_accesos_empresa(conexion)
    crear_tabla_terminales(conexion)
    r = conexion.execute("""
        SELECT id,plan_id,nombre_comercial,razon_social,cif,pais,zona_horaria,estado,
               terminal_email,terminal_password_hash,admin_email,admin_usuario,
               admin_password_hash,periodicidad,empresa_id,email_verificado
        FROM registros_empresa WHERE id=? LIMIT 1
    """, (registro_id,)).fetchone()
    if r is None:
        raise ValueError("La solicitud no existe.")
    if r[14] is not None:
        return r[14]
    if not r[15]:
        raise ValueError("El correo del administrador todavía no ha sido verificado.")
    if not all([r[8], r[9], r[10], r[11], r[12]]):
        raise ValueError("La solicitud no contiene todas las credenciales necesarias.")
    if conexion.execute("SELECT 1 FROM accesos_empresa WHERE email=? COLLATE NOCASE", (r[8],)).fetchone():
        raise ValueError("Ese correo ya está asociado al acceso de otra empresa.")
    if conexion.execute("SELECT 1 FROM administradores WHERE email=? COLLATE NOCASE", (r[10],)).fetchone():
        raise ValueError("Ese correo de administración ya está en uso.")

    ahora = datetime.now(timezone.utc).isoformat()
    slug = _generar_slug_unico(conexion, r[2])
    cur = conexion.execute("""
        INSERT INTO empresas(nombre,nombre_comercial,slug,cif,pais,zona_horaria,activo,fecha_alta)
        VALUES(?,?,?,?,?,?,1,?)
    """, (r[3], r[2], slug, r[4], r[5], r[6], ahora))
    empresa_id = cur.lastrowid

    conexion.execute("""
        INSERT INTO accesos_empresa(empresa_id,email,password_hash,activo,fecha_alta)
        VALUES(?,?,?,1,?)
    """, (empresa_id, r[8], r[9], ahora))
    conexion.execute("""
        INSERT INTO administradores(usuario,password_hash,empresa_id,email)
        VALUES(?,?,?,?)
    """, (r[11], r[12], empresa_id, r[10]))
    obtener_o_crear_terminal_inicial(conexion, empresa_id)
    crear_suscripcion(conexion, empresa_id, r[1], r[13], proveedor_pago, referencia_proveedor, "activa")
    conexion.execute("""
        UPDATE registros_empresa SET estado='confirmado',empresa_id=?,fecha_actualizacion=? WHERE id=?
    """, (empresa_id, ahora, registro_id))
    return empresa_id
