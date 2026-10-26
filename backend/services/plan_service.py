from datetime import datetime, timezone


def crear_tabla_planes(conexion):
    """
    Crea la tabla de planes comerciales de MAHORA.
    """

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS planes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            codigo TEXT NOT NULL COLLATE NOCASE UNIQUE,
            descripcion TEXT,
            precio_mensual_centimos INTEGER,
            precio_anual_centimos INTEGER,
            limite_empleados INTEGER,
            activo INTEGER NOT NULL DEFAULT 1,
            visible_publicamente INTEGER NOT NULL DEFAULT 1,
            orden INTEGER NOT NULL DEFAULT 0,
            fecha_alta TEXT NOT NULL,
            fecha_actualizacion TEXT NOT NULL,

            CHECK (
                precio_mensual_centimos IS NULL
                OR precio_mensual_centimos >= 0
            ),

            CHECK (
                precio_anual_centimos IS NULL
                OR precio_anual_centimos >= 0
            ),

            CHECK (
                limite_empleados IS NULL
                OR limite_empleados > 0
            ),

            CHECK (
                activo IN (0, 1)
            ),

            CHECK (
                visible_publicamente IN (0, 1)
            )
        )
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_planes_activo
        ON planes (activo)
    """)

    conexion.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_planes_visible_orden
        ON planes (
            visible_publicamente,
            orden
        )
    """)


def asegurar_estructura_planes(conexion):
    """
    Garantiza que exista la estructura de planes.
    """

    crear_tabla_planes(conexion)


def obtener_planes(conexion):
    """
    Devuelve todos los planes para el Superadmin.
    """

    asegurar_estructura_planes(conexion)

    return conexion.execute("""
        SELECT
            id,
            nombre,
            codigo,
            descripcion,
            precio_mensual_centimos,
            precio_anual_centimos,
            limite_empleados,
            activo,
            visible_publicamente,
            orden,
            fecha_alta,
            fecha_actualizacion
        FROM planes
        ORDER BY
            orden ASC,
            nombre COLLATE NOCASE ASC
    """).fetchall()


def obtener_planes_publicos(conexion):
    """
    Devuelve exclusivamente los planes que pueden
    mostrarse en la web comercial de MAHORA.

    Un plan debe estar activo y marcado como visible
    públicamente.
    """

    asegurar_estructura_planes(conexion)

    return conexion.execute("""
        SELECT
            id,
            nombre,
            codigo,
            descripcion,
            precio_mensual_centimos,
            precio_anual_centimos,
            limite_empleados,
            activo,
            visible_publicamente,
            orden,
            fecha_alta,
            fecha_actualizacion
        FROM planes
        WHERE activo = 1
          AND visible_publicamente = 1
        ORDER BY
            orden ASC,
            nombre COLLATE NOCASE ASC
    """).fetchall()


def obtener_plan_por_id(
    conexion,
    plan_id,
):
    """
    Obtiene un plan concreto por ID.
    """

    asegurar_estructura_planes(conexion)

    return conexion.execute("""
        SELECT
            id,
            nombre,
            codigo,
            descripcion,
            precio_mensual_centimos,
            precio_anual_centimos,
            limite_empleados,
            activo,
            visible_publicamente,
            orden,
            fecha_alta,
            fecha_actualizacion
        FROM planes
        WHERE id = ?
        LIMIT 1
    """, (
        plan_id,
    )).fetchone()


def crear_plan(
    conexion,
    nombre,
    codigo,
    descripcion=None,
    precio_mensual_centimos=None,
    precio_anual_centimos=None,
    limite_empleados=None,
    activo=True,
    visible_publicamente=True,
    orden=0,
):
    """
    Crea un nuevo plan comercial de MAHORA.

    Los precios se almacenan en céntimos.
    """

    nombre = (
        nombre
        or ""
    ).strip()

    codigo = (
        codigo
        or ""
    ).strip().lower()

    descripcion = (
        descripcion
        or ""
    ).strip() or None

    if not nombre:
        raise ValueError(
            "El nombre del plan es obligatorio."
        )

    if not codigo:
        raise ValueError(
            "El código del plan es obligatorio."
        )

    if any(
        caracter.isspace()
        for caracter in codigo
    ):
        raise ValueError(
            "El código del plan no puede contener espacios."
        )

    if (
        precio_mensual_centimos is not None
        and precio_mensual_centimos < 0
    ):
        raise ValueError(
            "El precio mensual no puede ser negativo."
        )

    if (
        precio_anual_centimos is not None
        and precio_anual_centimos < 0
    ):
        raise ValueError(
            "El precio anual no puede ser negativo."
        )

    if (
        limite_empleados is not None
        and limite_empleados <= 0
    ):
        raise ValueError(
            "El límite de empleados debe ser mayor que cero."
        )

    asegurar_estructura_planes(conexion)

    plan_existente = conexion.execute("""
        SELECT id
        FROM planes
        WHERE codigo = ?
        LIMIT 1
    """, (
        codigo,
    )).fetchone()

    if plan_existente is not None:
        raise ValueError(
            "Ya existe un plan con ese código interno."
        )

    ahora = datetime.now(
        timezone.utc
    ).isoformat()

    cursor = conexion.execute("""
        INSERT INTO planes (
            nombre,
            codigo,
            descripcion,
            precio_mensual_centimos,
            precio_anual_centimos,
            limite_empleados,
            activo,
            visible_publicamente,
            orden,
            fecha_alta,
            fecha_actualizacion
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        nombre,
        codigo,
        descripcion,
        precio_mensual_centimos,
        precio_anual_centimos,
        limite_empleados,
        1 if activo else 0,
        1 if visible_publicamente else 0,
        orden,
        ahora,
        ahora,
    ))

    return cursor.lastrowid