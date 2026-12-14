DIAS = [
    (0, "Lunes"), (1, "Martes"), (2, "Miércoles"), (3, "Jueves"),
    (4, "Viernes"), (5, "Sábado"), (6, "Domingo"),
]


def asegurar_estructura_horarios(conexion):
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS horarios_empleado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER NOT NULL,
            empleado_id INTEGER NOT NULL,
            dia_semana INTEGER NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1,
            hora_inicio TEXT,
            hora_fin TEXT,
            descanso_minutos INTEGER NOT NULL DEFAULT 0,
            UNIQUE (empleado_id, dia_semana),
            CHECK (dia_semana BETWEEN 0 AND 6),
            CHECK (descanso_minutos >= 0),
            FOREIGN KEY (empresa_id) REFERENCES empresas(id),
            FOREIGN KEY (empleado_id) REFERENCES empleados(id)
        )
    """)
    columnas = {r[1] for r in conexion.execute("PRAGMA table_info(horarios_empleado)")}
    for columna in ("hora_inicio_2", "hora_fin_2"):
        if columna not in columnas:
            conexion.execute(f"ALTER TABLE horarios_empleado ADD COLUMN {columna} TEXT")
    conexion.execute("CREATE INDEX IF NOT EXISTS idx_horarios_empresa ON horarios_empleado (empresa_id, empleado_id)")


def minutos_horario(hora_inicio, hora_fin, descanso_minutos=0):
    if not hora_inicio or not hora_fin:
        return 0
    hi, mi = map(int, hora_inicio.split(":"))
    hf, mf = map(int, hora_fin.split(":"))
    total = (hf * 60 + mf) - (hi * 60 + mi) - int(descanso_minutos or 0)
    return max(0, total)


def guardar_horario(conexion, empresa_id, empleado_id, dia_semana, activo, hora_inicio, hora_fin, descanso_minutos, hora_inicio_2=None, hora_fin_2=None):
    asegurar_estructura_horarios(conexion)
    pertenece = conexion.execute(
        "SELECT 1 FROM empleados WHERE id=? AND empresa_id=? LIMIT 1",
        (empleado_id, empresa_id),
    ).fetchone()
    if not pertenece:
        raise ValueError("El empleado no pertenece a tu empresa.")
    dia_semana = int(dia_semana)
    descanso_minutos = int(descanso_minutos or 0)
    if dia_semana < 0 or dia_semana > 6 or descanso_minutos < 0:
        raise ValueError("Horario no válido.")
    hora_inicio_2 = hora_inicio_2 or None
    hora_fin_2 = hora_fin_2 or None
    if activo:
        from datetime import time
        for valor in (hora_inicio, hora_fin, hora_inicio_2, hora_fin_2):
            if valor:
                try:
                    if len(valor) != 5 or time.fromisoformat(valor).strftime("%H:%M") != valor:
                        raise ValueError()
                except ValueError:
                    raise ValueError("Introduce horas válidas (HH:MM).")
        if bool(hora_inicio_2) != bool(hora_fin_2):
            raise ValueError("Completa las dos horas del segundo tramo.")
        if hora_inicio_2 and (not hora_fin or hora_inicio_2 < hora_fin or hora_fin_2 <= hora_inicio_2):
            raise ValueError("Los tramos deben estar ordenados y no solaparse.")
        if not hora_inicio or not hora_fin:
            raise ValueError("Indica hora de inicio y fin.")
        if minutos_horario(hora_inicio, hora_fin, descanso_minutos) <= 0:
            raise ValueError("La hora de fin debe ser posterior al inicio y al descanso.")
    else:
        hora_inicio = None
        hora_fin = None
        descanso_minutos = 0
        hora_inicio_2 = hora_fin_2 = None
    conexion.execute("""
        INSERT INTO horarios_empleado (empresa_id, empleado_id, dia_semana, activo, hora_inicio, hora_fin, descanso_minutos, hora_inicio_2, hora_fin_2)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(empleado_id, dia_semana) DO UPDATE SET
            empresa_id=excluded.empresa_id, activo=excluded.activo,
            hora_inicio=excluded.hora_inicio, hora_fin=excluded.hora_fin,
            descanso_minutos=excluded.descanso_minutos, hora_inicio_2=excluded.hora_inicio_2, hora_fin_2=excluded.hora_fin_2
    """, (empresa_id, empleado_id, dia_semana, 1 if activo else 0, hora_inicio, hora_fin, descanso_minutos, hora_inicio_2, hora_fin_2))


def obtener_horarios_empresa(conexion, empresa_id):
    asegurar_estructura_horarios(conexion)
    empleados = conexion.execute(
        "SELECT id,nombre,activo FROM empleados WHERE empresa_id=? ORDER BY nombre", (empresa_id,)
    ).fetchall()
    filas = conexion.execute("""
        SELECT empleado_id,dia_semana,activo,hora_inicio,hora_fin,descanso_minutos,hora_inicio_2,hora_fin_2
        FROM horarios_empleado WHERE empresa_id=? ORDER BY empleado_id,dia_semana
    """, (empresa_id,)).fetchall()
    mapa = {(f[0], f[1]): f for f in filas}
    resultado = []
    for emp in empleados:
        semana = []
        total = 0
        for numero, nombre_dia in DIAS:
            f = mapa.get((emp[0], numero))
            dato = {
                "dia": numero, "nombre": nombre_dia,
                "activo": bool(f[2]) if f else False,
                "inicio": f[3] if f else "09:00",
                "fin": f[4] if f else "17:00",
                "descanso": f[5] if f else 0,
                "inicio2": f[6] if f else None, "fin2": f[7] if f else None,
            }
            if dato["activo"]:
                total += minutos_horario(dato["inicio"], dato["fin"], dato["descanso"]) + minutos_horario(dato["inicio2"], dato["fin2"])
            semana.append(dato)
        resultado.append({"id": emp[0], "nombre": emp[1], "activo": emp[2], "semana": semana, "minutos_semana": total})
    return resultado
