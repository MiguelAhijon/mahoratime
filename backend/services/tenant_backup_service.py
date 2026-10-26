import hashlib, json, zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
TENANT_BACKUP_DIR = BASE_DIR / "backups_empresas"
FORMATO_VERSION = 1


def _dir_empresa(empresa_id):
    ruta = TENANT_BACKUP_DIR / f"empresa_{int(empresa_id)}"; ruta.mkdir(parents=True, exist_ok=True); return ruta


def _filas_dict(cursor):
    columnas=[d[0] for d in cursor.description]
    return [dict(zip(columnas,f)) for f in cursor.fetchall()]


def crear_backup_empresa(conexion, empresa_id):
    empresa=conexion.execute("SELECT id,nombre,nombre_comercial,slug,cif,pais,zona_horaria FROM empresas WHERE id=?",(empresa_id,)).fetchone()
    if empresa is None: raise ValueError("La empresa no existe.")
    empleados=_filas_dict(conexion.execute("SELECT id,nombre,activo FROM empleados WHERE empresa_id=? ORDER BY id",(empresa_id,)))
    ids=[e['id'] for e in empleados]
    if ids:
        marks=','.join('?'*len(ids))
        fichajes=_filas_dict(conexion.execute(f"SELECT id,empleado_id,tipo,fecha,hora,firma,fecha_hora,modalidad,metodo_autenticacion,origen_fichaje,credencial_verificada FROM fichajes WHERE empleado_id IN ({marks}) ORDER BY id",ids))
        credenciales=_filas_dict(conexion.execute(f"SELECT id,empleado_id,credential_id,public_key,sign_count,nombre_dispositivo,fecha_registro,ultimo_uso,activo FROM credenciales_webauthn WHERE empleado_id IN ({marks}) ORDER BY id",ids))
    else: fichajes=[]; credenciales=[]
    fichaje_ids=[f['id'] for f in fichajes]
    if fichaje_ids:
        marks=','.join('?'*len(fichaje_ids))
        correcciones=_filas_dict(conexion.execute(f"""SELECT c.id,c.fichaje_id,c.accion,c.motivo,c.fecha_correccion,a.usuario AS administrador_usuario
            FROM correcciones c JOIN administradores a ON a.id=c.administrador_id WHERE c.fichaje_id IN ({marks}) ORDER BY c.id""",fichaje_ids))
    else: correcciones=[]
    payload={"empresa":{"id":empresa[0],"nombre":empresa[1],"nombre_comercial":empresa[2],"slug":empresa[3],"cif":empresa[4],"pais":empresa[5],"zona_horaria":empresa[6]},"empleados":empleados,"fichajes":fichajes,"correcciones":correcciones,"credenciales_webauthn":credenciales}
    datos=json.dumps(payload,ensure_ascii=False,sort_keys=True,indent=2).encode('utf-8')
    manifest={"formato":"MAHORATIME_TENANT_BACKUP","version":FORMATO_VERSION,"empresa_id":empresa_id,"empresa_slug":empresa[3],"creado":datetime.now(timezone.utc).isoformat(),"sha256_datos":hashlib.sha256(datos).hexdigest(),"registros":{k:len(v) for k,v in payload.items() if isinstance(v,list)}}
    nombre=f"mahoratime_{empresa[3]}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip"; ruta=_dir_empresa(empresa_id)/nombre
    with zipfile.ZipFile(ruta,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2)); z.writestr('datos.json',datos)
    return ruta


def listar_backups_empresa(empresa_id):
    ruta=_dir_empresa(empresa_id); resultado=[]
    for p in sorted(ruta.glob('mahoratime_*.zip'),key=lambda x:x.stat().st_mtime,reverse=True):
        try:
            with zipfile.ZipFile(p) as z: m=json.loads(z.read('manifest.json')); d=z.read('datos.json'); valido=m.get('empresa_id')==empresa_id and hashlib.sha256(d).hexdigest()==m.get('sha256_datos')
        except Exception: m={}; valido=False
        resultado.append({"nombre":p.name,"fecha":datetime.fromtimestamp(p.stat().st_mtime).strftime('%d/%m/%Y'),"hora":datetime.fromtimestamp(p.stat().st_mtime).strftime('%H:%M:%S'),"tamano":round(p.stat().st_size/1024/1024,2),"valido":valido,"tipo":"Empresa"})
    return resultado


def obtener_ruta_backup_empresa(empresa_id,nombre):
    nombre=Path(nombre or '').name; ruta=(_dir_empresa(empresa_id)/nombre).resolve(); base=_dir_empresa(empresa_id).resolve()
    if ruta.parent != base or not ruta.exists(): raise ValueError("La copia no existe.")
    return ruta


def restaurar_backup_empresa(conexion, empresa_id, nombre):
    ruta=obtener_ruta_backup_empresa(empresa_id,nombre)
    with zipfile.ZipFile(ruta) as z:
        manifest=json.loads(z.read('manifest.json')); datos_raw=z.read('datos.json'); datos=json.loads(datos_raw)
    if manifest.get('empresa_id') != empresa_id or datos.get('empresa',{}).get('id') != empresa_id: raise ValueError("Esta copia pertenece a otra empresa.")
    if hashlib.sha256(datos_raw).hexdigest()!=manifest.get('sha256_datos'): raise ValueError("La copia no supera la comprobación de integridad.")
    # Snapshot de seguridad del estado actual antes de tocar datos.
    crear_backup_empresa(conexion, empresa_id)
    empleados_actuales=[r[0] for r in conexion.execute("SELECT id FROM empleados WHERE empresa_id=?",(empresa_id,)).fetchall()]
    if empleados_actuales:
        marks=','.join('?'*len(empleados_actuales)); fichajes_actuales=[r[0] for r in conexion.execute(f"SELECT id FROM fichajes WHERE empleado_id IN ({marks})",empleados_actuales).fetchall()]
        if fichajes_actuales:
            fm=','.join('?'*len(fichajes_actuales)); conexion.execute(f"DELETE FROM correcciones WHERE fichaje_id IN ({fm})",fichajes_actuales)
        conexion.execute(f"DELETE FROM credenciales_webauthn WHERE empleado_id IN ({marks})",empleados_actuales)
        conexion.execute(f"DELETE FROM fichajes WHERE empleado_id IN ({marks})",empleados_actuales)
        conexion.execute("DELETE FROM empleados WHERE empresa_id=?",(empresa_id,))
    emp_map={}
    for e in datos['empleados']:
        cur=conexion.execute("INSERT INTO empleados(nombre,activo,empresa_id) VALUES(?,?,?)",(e['nombre'],e['activo'],empresa_id)); emp_map[e['id']]=cur.lastrowid
    fich_map={}
    for f in datos['fichajes']:
        cur=conexion.execute("""INSERT INTO fichajes(empleado_id,tipo,fecha,hora,firma,fecha_hora,modalidad,metodo_autenticacion,origen_fichaje,credencial_verificada) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (emp_map[f['empleado_id']],f['tipo'],f['fecha'],f['hora'],f['firma'],f['fecha_hora'],f['modalidad'],f['metodo_autenticacion'],f['origen_fichaje'],f['credencial_verificada'])); fich_map[f['id']]=cur.lastrowid
    for c in datos['correcciones']:
        admin=conexion.execute("SELECT id FROM administradores WHERE empresa_id=? AND usuario=? COLLATE NOCASE LIMIT 1",(empresa_id,c['administrador_usuario'])).fetchone()
        if admin: conexion.execute("INSERT INTO correcciones(fichaje_id,administrador_id,accion,motivo,fecha_correccion) VALUES(?,?,?,?,?)",(fich_map[c['fichaje_id']],admin[0],c['accion'],c['motivo'],c['fecha_correccion']))
    for cr in datos.get('credenciales_webauthn',[]):
        conexion.execute("""INSERT INTO credenciales_webauthn(empleado_id,credential_id,public_key,sign_count,nombre_dispositivo,fecha_registro,ultimo_uso,activo) VALUES(?,?,?,?,?,?,?,?)""",
            (emp_map[cr['empleado_id']],cr['credential_id'],cr['public_key'],cr['sign_count'],cr['nombre_dispositivo'],cr['fecha_registro'],cr['ultimo_uso'],cr['activo']))
    return True
