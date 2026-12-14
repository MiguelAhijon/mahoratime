<div align="center">

# MAHORATIME

**Plataforma SaaS multiempresa de control horario y gestión de empleados**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![WebAuthn](https://img.shields.io/badge/Identity-WebAuthn-2563EB)
![Cloudflare](https://img.shields.io/badge/Cloudflare-F38020?logo=cloudflare&logoColor=white)

*Proyecto profesional de ingeniería del software · Diciembre de 2026*

[Funcionalidades](#funcionalidades) · [Arquitectura](#arquitectura) · [Instalación](#instalación-local) · [Documentación](#documentación)

</div>

## Sobre el proyecto

MAHORATIME es una aplicación web desarrollada durante mis prácticas en **Informática MAIS**. Nació para digitalizar el registro de entradas y salidas de empleados y evolucionó hacia una plataforma multiempresa que centraliza la gestión de jornadas, horarios, ausencias, identidad y administración.

El proyecto combina desarrollo full-stack, diseño de bases de datos, lógica de negocio, autenticación, control de acceso, pruebas automatizadas y despliegue web.

## Funcionalidades

| Área | Capacidades |
| --- | --- |
| Control horario | Entradas, salidas, descansos, modalidades de trabajo y validación de registros. |
| Terminal compartido | Acceso independiente por empresa y fichaje mediante PIN personal. |
| Portal del empleado | Acceso mediante correo y passkey, consulta de fichajes, horarios, vacaciones y documentos. |
| Administración | Dashboard, gestión de empleados, jornadas, incidencias y correcciones. |
| Planificación | Horarios semanales, vacaciones, ausencias y calendario. |
| Organización | Centros de trabajo, departamentos y perfiles laborales. |
| Análisis | Comparación de horas previstas y trabajadas, balances e informes. |
| Exportación | CSV, Excel y PDF. |
| Multiempresa | Contexto empresarial independiente, usuarios, terminales y configuración por tenant. |
| Seguridad | Roles, permisos, auditoría, WebAuthn y copias de seguridad. |
| Gestión SaaS | Catálogo de planes, registro, verificación de correo, checkout de prueba, aprovisionamiento y suscripciones. |
| Administración global | Command Center para empresas, planes y suscripciones. |

## Cómo funciona

### Terminal compartido

1. La empresa abre su terminal con sus propias credenciales.
2. El trabajador introduce su PIN personal de seis dígitos.
3. El sistema identifica al empleado y registra automáticamente la entrada o salida según su estado, sin firma en este flujo.
4. El movimiento queda disponible para su consulta administrativa.

### Acceso individual

El empleado introduce su correo personal y verifica su identidad mediante una passkey WebAuthn. Según el dispositivo, puede utilizar Face ID, Touch ID u otro mecanismo de autenticación compatible. El portal permite registrar la jornada y consultar información personal. El sistema también contempla firma mediante Canvas y autorización desde el móvil mediante QR en los flujos correspondientes.

### Administración empresarial

El administrador accede con el identificador de empresa y sus credenciales. Desde el panel puede gestionar empleados, supervisar jornadas, consultar incidencias, planificar horarios, gestionar ausencias, generar informes y administrar copias de seguridad según sus permisos.

### Alta de empresas

Selección de plan → registro de empresa y responsable → verificación de correo → checkout → aprovisionamiento → acceso empresarial.

El entorno de desarrollo admite correo en consola y pago simulado; estos modos no representan una integración comercial real.

## Arquitectura

```mermaid
flowchart TD
    A[Navegador web] --> B[Flask / Blueprints]
    B --> C[Web pública]
    B --> D[Portal empleado y terminal]
    B --> E[Administración de empresa]
    B --> F[Administración global]
    C --> G[Servicios de negocio]
    D --> G
    E --> G
    F --> G
    G --> H[(SQLite)]
```

La aplicación utiliza el patrón de factoría `create_app()` y una separación entre rutas, servicios y persistencia. Los Blueprints organizan las áreas funcionales; los servicios concentran las reglas de negocio y las operaciones reutilizables.

### Arquitectura multiempresa

Cada organización constituye un tenant. Las operaciones empresariales se contextualizan mediante `empresa_id` y la sesión correspondiente. El diseño separa la capa pública, la administración de cada empresa y la administración global de la plataforma.

### Roles y permisos

| Rol | Responsabilidad |
| --- | --- |
| Propietario | Administración completa del tenant. |
| Administrador | Gestión administrativa general. |
| RRHH | Gestión operativa de personas. |
| Supervisor | Consulta y operaciones autorizadas sobre incidencias y ausencias. |
| Consulta | Acceso principalmente de lectura. |
| Superadmin | Administración global, independiente de los tenants. |

## Seguridad y fiabilidad

- Hash de contraseñas y gestión de sesiones Flask.
- Cookies HttpOnly, SameSite y Secure según configuración.
- Protección CSRF y limitación de peticiones.
- Validación de permisos en backend y separación de credenciales.
- WebAuthn, passkeys y tokens temporales.
- Aislamiento lógico de información empresarial.
- Auditoría de operaciones administrativas.
- Copias de seguridad globales y por empresa, con recuperación de datos.
- Configuración sensible mediante variables de entorno no versionadas.

Estas medidas describen el diseño del sistema, no una certificación de seguridad ni de cumplimiento normativo.

## Tecnologías

| Capa | Tecnologías |
| --- | --- |
| Backend | Python, Flask, Werkzeug, Jinja2 |
| Frontend | HTML5, CSS3, JavaScript, Canvas API |
| Persistencia | SQL, SQLite |
| Identidad y seguridad | WebAuthn, Flask-WTF, Flask-Limiter, Cryptography, QRCode |
| Informes | openpyxl, ReportLab |
| Despliegue | Waitress, Cloudflare Tunnel |
| Calidad y desarrollo | pytest, Git, GitHub |

## Estructura del repositorio

```text
mahoratime/
├── backend/
│   ├── routes/          # Controladores y Blueprints
│   ├── services/        # Lógica de negocio
│   ├── __init__.py      # Factoría de aplicación
│   ├── config.py        # Configuración
│   └── database.py      # Persistencia
├── frontend/
│   ├── static/          # CSS, JavaScript e imágenes
│   └── templates/       # Vistas Jinja2
├── scripts/             # Utilidades
├── tests/               # Pruebas automatizadas
├── app.py               # Punto de entrada
├── crear_db.py          # Inicialización de base de datos
├── requirements.txt
├── MAHORATIME_Manual_Funcional_y_Tecnico.docx
└── README.md
```

## Instalación local

Requisitos: Python 3, Git y un navegador moderno.

```bash
git clone https://github.com/MiguelAhijon/mahoratime.git
cd mahoratime
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Configuración

Crear un archivo `.env` local con la configuración de desarrollo. Generar un secreto propio con `python -c "import secrets; print(secrets.token_hex(32))"` y utilizarlo en `SECRET_KEY`.

```dotenv
APP_ENV=development
SECRET_KEY=REEMPLAZAR_POR_SECRETO_GENERADO
WEBAUTHN_RP_ID=localhost
WEBAUTHN_RP_NAME=MAHORATIME
WEBAUTHN_ORIGIN=http://localhost:5000
PUBLIC_BASE_URL=http://localhost:5000
MAIL_MODE=console
PAYMENT_MODE=simulated
```

No versionar el archivo `.env` ni utilizar datos reales en un entorno de demostración. Para WebAuthn fuera de localhost se requiere HTTPS y una configuración coherente con el dominio.

### Ejecución

```bash
python app.py
```

Abrir `http://localhost:5000`. La aplicación incorpora lógica de inicialización y evolución del esquema SQLite; consultar el manual para la configuración de cuentas y empresas.

Como alternativa, ejecutar con Waitress:

```bash
waitress-serve --listen=127.0.0.1:5000 app:app
```

## Despliegue

```mermaid
flowchart LR
    A[Navegador] -->|HTTPS| B[Cloudflare Tunnel]
    B --> C[Waitress / WSGI]
    C --> D[Flask]
    D --> E[(SQLite)]
```

El entorno descrito corresponde al despliegue de desarrollo y demostración del proyecto, no a una garantía de disponibilidad comercial.

## Pruebas

El repositorio incluye pruebas automatizadas de autenticación, empleados, fichajes, terminales, jornadas, incidencias, informes, servicios de empresa, identidad, backups y administración global.

```bash
python -m pytest -q
```

Para ejecutar un módulo específico:

```bash
python -m pytest -q tests/test_terminal.py
```

## Documentación

[Manual funcional y técnico de MAHORATIME](MAHORATIME_Manual_Funcional_y_Tecnico.docx)

El manual complementa este README con información sobre el funcionamiento y la utilización de la aplicación.

## Autoría

**Miguel Ahijón Hormigos**  
Estudiante de 4.º curso de Ingeniería Informática · Universidad de Castilla-La Mancha (UCLM)

Proyecto desarrollado durante las prácticas en Informática MAIS, con enfoque en ingeniería del software, sistemas web, gestión de datos y seguridad.

[GitHub](https://github.com/MiguelAhijon) · [LinkedIn](https://www.linkedin.com/in/miguel-ahijon/)

---

<div align="center">
<strong>MAHORATIME</strong> · Control horario para equipos que avanzan.
</div>
