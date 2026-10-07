# Control horario - versión reorganizada

Esta versión separa claramente:

- `backend/`: Flask, rutas, acceso a SQLite y lógica de negocio.
- `frontend/`: plantillas HTML, CSS y JavaScript.
- `app.py`: punto de entrada mínimo.

## Importante: conservar tu base de datos

La base de datos NO se incluye en este ZIP para evitar sobrescribir tus datos.

Copia tu archivo actual:

`control_horario.db`

a la raíz de esta carpeta, al mismo nivel que `app.py`.

## Arranque

Con el entorno virtual activado:

```powershell
pip install -r requirements.txt
python app.py
```

Abre:

`http://127.0.0.1:5000`

## Estructura

```text
control_horario_reorganizado/
├── app.py
├── requirements.txt
├── backend/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── routes/
│   │   ├── fichajes.py
│   │   ├── auth.py
│   │   ├── admin.py
│   │   ├── empleados.py
│   │   └── jornadas.py
│   └── services/
│       └── jornadas_service.py
└── frontend/
    ├── templates/
    └── static/
```

Esta fase reorganiza el código que ya funcionaba. Incidencias, informes,
auditoría y el rediseño visual se incorporarán después sobre esta base.
