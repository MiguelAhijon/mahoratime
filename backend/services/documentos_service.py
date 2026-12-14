from datetime import datetime
from pathlib import Path
import secrets
import uuid

from flask import current_app
from werkzeug.utils import secure_filename

from backend.services.auditoria_service import registrar_evento


MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
CATEGORIAS = (
    "Justificante médico",
    "Baja o alta médica",
    "Permiso",
    "Nómina o documento laboral",
    "Comunicación de empresa",
    "Otro",
)


def asegurar_estructura_documentos(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS accesos_documentos_empleado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            empleado_id INTEGER NOT NULL UNIQUE,
            token TEXT NOT NULL UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1,
            fecha_creacion TEXT NOT NULL,
            ultimo_uso TEXT,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (empleado_id) REFERENCES empleados(id)
        )
    """)
    conexion.execute("""
        CREATE INDEX IF NOT EXISTS idx_accesos_documentos_empresa
        ON accesos_documentos_empleado (empresa_id, activo)
    """)
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS documentos_empleado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            empleado_id INTEGER NOT NULL,
            remitente_tipo TEXT NOT NULL CHECK(remitente_tipo IN ('empleado','admin')),
            administrador_id INTEGER,
            titulo TEXT NOT NULL,
            categoria TEXT NOT NULL,
            nombre_original TEXT NOT NULL,
            nombre_interno TEXT NOT NULL UNIQUE,
            mime_type TEXT NOT NULL DEFAULT 'application/pdf',
            tamano_bytes INTEGER NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente'
                CHECK(estado IN ('pendiente','aprobado','rechazado','entregado')),
            comentario_revision TEXT,
            fecha_subida TEXT NOT NULL,
            fecha_revision TEXT,
            revisado_por INTEGER,
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (empleado_id) REFERENCES empleados(id),
            FOREIGN KEY (administrador_id) REFERENCES administradores(id),
            FOREIGN KEY (revisado_por) REFERENCES administradores(id)
        )
    """)
    conexion.execute("""
        CREATE INDEX IF NOT EXISTS idx_documentos_empresa_fecha
        ON documentos_empleado (empresa_id, fecha_subida DESC)
    """)
    conexion.execute("""
        CREATE INDEX IF NOT EXISTS idx_documentos_empleado_fecha
        ON documentos_empleado (empleado_id, fecha_subida DESC)
    """)


def _ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def obtener_o_crear_acceso(conexion, empresa_id, empleado_id, regenerar=False):
    asegurar_estructura_documentos(conexion)
    empleado = conexion.execute(
        "SELECT id, nombre, activo FROM empleados WHERE id=? AND empresa_id=?",
        (empleado_id, empresa_id),
    ).fetchone()
    if not empleado:
        raise ValueError("El empleado no existe en esta empresa.")

    acceso = conexion.execute("""
        SELECT id, token, activo, fecha_creacion, ultimo_uso
        FROM accesos_documentos_empleado
        WHERE empleado_id=? AND empresa_id=?
    """, (empleado_id, empresa_id)).fetchone()

    if acceso and not regenerar:
        if not acceso[2]:
            conexion.execute(
                "UPDATE accesos_documentos_empleado SET activo=1 WHERE id=?",
                (acceso[0],),
            )
        return acceso[1]

    token = secrets.token_urlsafe(32)
    if acceso:
        conexion.execute("""
            UPDATE accesos_documentos_empleado
            SET token=?, activo=1, fecha_creacion=?, ultimo_uso=NULL
            WHERE id=?
        """, (token, _ahora(), acceso[0]))
    else:
        conexion.execute("""
            INSERT INTO accesos_documentos_empleado
            (empresa_id, empleado_id, token, activo, fecha_creacion)
            VALUES (?, ?, ?, 1, ?)
        """, (empresa_id, empleado_id, token, _ahora()))
    return token


def obtener_acceso_por_token(conexion, token):
    asegurar_estructura_documentos(conexion)
    fila = conexion.execute("""
        SELECT a.id, a.empresa_id, a.empleado_id, e.nombre, e.activo
        FROM accesos_documentos_empleado a
        JOIN empleados e ON e.id=a.empleado_id AND e.empresa_id=a.empresa_id
        WHERE a.token=? AND a.activo=1
    """, (token,)).fetchone()
    if fila:
        conexion.execute(
            "UPDATE accesos_documentos_empleado SET ultimo_uso=? WHERE id=?",
            (_ahora(), fila[0]),
        )
    return fila


def listar_accesos_empresa(conexion, empresa_id):
    asegurar_estructura_documentos(conexion)
    return conexion.execute("""
        SELECT e.id, e.nombre, e.activo, a.token, a.fecha_creacion, a.ultimo_uso
        FROM empleados e
        LEFT JOIN accesos_documentos_empleado a
          ON a.empleado_id=e.id AND a.empresa_id=e.empresa_id AND a.activo=1
        WHERE e.empresa_id=?
        ORDER BY e.nombre
    """, (empresa_id,)).fetchall()


def listar_documentos_empresa(conexion, empresa_id):
    asegurar_estructura_documentos(conexion)
    return conexion.execute("""
        SELECT d.id, d.empleado_id, e.nombre, d.remitente_tipo, d.titulo,
               d.categoria, d.nombre_original, d.tamano_bytes, d.estado,
               d.comentario_revision, d.fecha_subida, d.fecha_revision,
               a.usuario, r.usuario
        FROM documentos_empleado d
        JOIN empleados e ON e.id=d.empleado_id AND e.empresa_id=d.empresa_id
        LEFT JOIN administradores a ON a.id=d.administrador_id
        LEFT JOIN administradores r ON r.id=d.revisado_por
        WHERE d.empresa_id=?
        ORDER BY d.fecha_subida DESC, d.id DESC
    """, (empresa_id,)).fetchall()


def listar_documentos_empleado(conexion, empresa_id, empleado_id):
    asegurar_estructura_documentos(conexion)
    return conexion.execute("""
        SELECT id, remitente_tipo, titulo, categoria, nombre_original,
               tamano_bytes, estado, comentario_revision, fecha_subida, fecha_revision
        FROM documentos_empleado
        WHERE empresa_id=? AND empleado_id=?
        ORDER BY fecha_subida DESC, id DESC
    """, (empresa_id, empleado_id)).fetchall()


def _carpeta_documentos(empresa_id, empleado_id):
    base = Path(current_app.root_path).resolve().parent
    carpeta = base / "storage" / "documentos" / f"empresa_{empresa_id}" / f"empleado_{empleado_id}"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def guardar_pdf(conexion, *, empresa_id, empleado_id, archivo, titulo, categoria,
                remitente_tipo, administrador_id=None):
    asegurar_estructura_documentos(conexion)
    titulo = (titulo or "").strip()
    categoria = (categoria or "Otro").strip()
    if not titulo:
        raise ValueError("Indica un título para el documento.")
    if categoria not in CATEGORIAS:
        categoria = "Otro"
    if archivo is None or not archivo.filename:
        raise ValueError("Selecciona un archivo PDF.")

    nombre_original = secure_filename(archivo.filename) or "documento.pdf"
    if not nombre_original.lower().endswith(".pdf"):
        raise ValueError("Solo se permiten archivos PDF.")

    contenido = archivo.read(MAX_DOCUMENT_SIZE + 1)
    if len(contenido) > MAX_DOCUMENT_SIZE:
        raise ValueError("El PDF supera el límite de 10 MB.")
    if not contenido.startswith(b"%PDF-"):
        raise ValueError("El archivo no parece ser un PDF válido.")

    empleado = conexion.execute(
        "SELECT id FROM empleados WHERE id=? AND empresa_id=?",
        (empleado_id, empresa_id),
    ).fetchone()
    if not empleado:
        raise ValueError("El empleado no pertenece a esta empresa.")

    nombre_interno = f"{uuid.uuid4().hex}.pdf"
    destino = _carpeta_documentos(empresa_id, empleado_id) / nombre_interno
    destino.write_bytes(contenido)

    estado = "pendiente" if remitente_tipo == "empleado" else "entregado"
    cursor = conexion.execute("""
        INSERT INTO documentos_empleado (
            empresa_id, empleado_id, remitente_tipo, administrador_id,
            titulo, categoria, nombre_original, nombre_interno, mime_type,
            tamano_bytes, estado, fecha_subida
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'application/pdf', ?, ?, ?)
    """, (
        empresa_id, empleado_id, remitente_tipo, administrador_id,
        titulo, categoria, nombre_original, nombre_interno,
        len(contenido), estado, _ahora(),
    ))
    documento_id = cursor.lastrowid
    registrar_evento(
        conexion, empresa_id, administrador_id,
        "Documento subido", "documento", documento_id,
        f"{remitente_tipo}: {titulo}", actor_tipo=remitente_tipo,
    )
    return documento_id


def obtener_documento(conexion, documento_id, empresa_id, empleado_id=None):
    asegurar_estructura_documentos(conexion)
    params = [documento_id, empresa_id]
    filtro = ""
    if empleado_id is not None:
        filtro = " AND empleado_id=?"
        params.append(empleado_id)
    return conexion.execute(f"""
        SELECT id, empresa_id, empleado_id, nombre_original, nombre_interno,
               mime_type, titulo, estado, remitente_tipo
        FROM documentos_empleado
        WHERE id=? AND empresa_id=? {filtro}
    """, tuple(params)).fetchone()


def ruta_documento(documento):
    return _carpeta_documentos(documento[1], documento[2]) / documento[4]


def revisar_documento(conexion, empresa_id, documento_id, administrador_id, estado, comentario):
    asegurar_estructura_documentos(conexion)
    if estado not in ("aprobado", "rechazado"):
        raise ValueError("Estado de revisión no válido.")
    documento = conexion.execute("""
        SELECT id, remitente_tipo, titulo
        FROM documentos_empleado
        WHERE id=? AND empresa_id=?
    """, (documento_id, empresa_id)).fetchone()
    if not documento:
        raise ValueError("El documento no existe.")
    if documento[1] != "empleado":
        raise ValueError("Solo se revisan documentos enviados por empleados.")
    conexion.execute("""
        UPDATE documentos_empleado
        SET estado=?, comentario_revision=?, fecha_revision=?, revisado_por=?
        WHERE id=? AND empresa_id=?
    """, (estado, (comentario or "").strip(), _ahora(), administrador_id, documento_id, empresa_id))
    registrar_evento(
        conexion, empresa_id, administrador_id,
        f"Documento {estado}", "documento", documento_id,
        documento[2], actor_tipo="admin",
    )
