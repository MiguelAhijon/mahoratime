# MAHORATIME

**Plataforma SaaS multiempresa de control horario, gestión de jornadas y organización del tiempo de trabajo.**

MAHORATIME centraliza el fichaje de empleados, la verificación de identidad, los horarios, las ausencias, la organización interna, los informes y la trazabilidad administrativa en una única aplicación web. El proyecto nació como una solución interna de control horario y ha evolucionado hasta una arquitectura multiempresa con contratación, planes, suscripciones, aprovisionamiento automático y un Command Center global de administración.

> **Estado del proyecto — octubre de 2026:** versión funcional avanzada en desarrollo. La lógica principal multiempresa está implementada y el frontend se encuentra en fase de unificación visual premium. El correo y el pago reales siguen pendientes de integración para producción.

---

## Índice

- [Visión del producto](#visión-del-producto)
- [Estado actual](#estado-actual)
- [Funcionalidades](#funcionalidades)
- [Arquitectura multiempresa](#arquitectura-multiempresa)
- [Flujos principales](#flujos-principales)
- [Roles y permisos](#roles-y-permisos)
- [Seguridad](#seguridad)
- [Tecnologías](#tecnologías)
- [Arquitectura técnica](#arquitectura-técnica)
- [Modelo de datos](#modelo-de-datos)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Instalación local](#instalación-local)
- [Configuración](#configuración)
- [Ejecución](#ejecución)
- [Pruebas](#pruebas)
- [Despliegue actual](#despliegue-actual)
- [Backups](#backups)
- [Roadmap](#roadmap)
- [Origen y evolución](#origen-y-evolución)
- [Autoría](#autoría)

---

## Visión del producto

MAHORATIME busca que el control horario deje de ser una tarea aislada y pase a formar parte de un sistema operativo sencillo para la gestión diaria de una empresa.

La plataforma está diseñada alrededor de cuatro principios:

1. **Rapidez:** fichar debe requerir el mínimo número de pasos posible.
2. **Confianza:** cada movimiento debe quedar correctamente identificado y trazado.
3. **Aislamiento:** los datos y operaciones de cada empresa deben permanecer separados.
4. **Claridad:** empleados, jornadas, horarios, ausencias e incidencias deben poder entenderse desde un mismo panel.

El producto se plantea como una plataforma web preparada para evolucionar posteriormente hacia aplicaciones móviles para iOS y Android.

---

## Estado actual

Actualmente MAHORATIME dispone de una base funcional que cubre el ciclo completo de una empresa dentro de la plataforma:

**Contratación → alta automática → acceso de empresa → terminal de fichaje → administración → gestión del equipo → supervisión y reporting.**

El sistema cuenta además con una capa global de administración independiente para gestionar la plataforma SaaS.

### Situación por áreas

| Área | Estado |
| --- | --- |
| Web pública MAHORATIME | Funcional, rediseño premium en curso |
| Catálogo de planes | Funcional |
| Registro de empresas | Funcional |
| Verificación de email | Funcional; proveedor real pendiente |
| Checkout | Flujo funcional con pago simulado en desarrollo |
| Aprovisionamiento automático | Funcional |
| Multiempresa / aislamiento de tenants | Funcional |
| Terminal compartido | Funcional |
| Fichaje entrada/salida | Funcional |
| Firma digital | Funcional |
| Passkeys / WebAuthn | Funcional |
| Panel administrativo | Funcional |
| Empleados | Funcional |
| Jornadas e incidencias | Funcional |
| Horarios | Funcional |
| Vacaciones y ausencias | Funcional |
| Calendario | Funcional |
| Organización | Funcional |
| Previsto vs. trabajado | Funcional |
| Informes CSV / Excel / PDF | Funcional |
| Auditoría | Funcional |
| Roles administrativos | Funcional |
| Backups globales | Funcional |
| Backups por empresa | Funcional |
| Command Center Superadmin | Funcional |
| Suscripciones | Gestión interna funcional |
| Pago real / webhooks | Pendiente |
| Email transaccional de producción | Pendiente |
| App iOS / Android | Roadmap |

---

## Funcionalidades

### 1. Web pública y contratación

MAHORATIME dispone de una capa pública separada del área privada del producto.

Incluye:

- Landing comercial.
- Página de precios alimentada por los planes configurados en la plataforma.
- Selección de plan y periodicidad.
- Registro del responsable y de la empresa.
- Creación de las credenciales del administrador inicial.
- Verificación del correo mediante código temporal.
- Checkout.
- Aprovisionamiento automático tras la confirmación del pago.
- Pantalla de activación completada.

En desarrollo, el sistema puede trabajar con `PAYMENT_MODE=simulated`. Este mecanismo permite probar el ciclo completo sin conectar todavía una pasarela de pago real.

### 2. Multiempresa

Cada organización funciona como un **tenant independiente**.

El sistema mantiene separación por `empresa_id` en las áreas que contienen información empresarial, de modo que una empresa no debe visualizar ni modificar empleados, fichajes, horarios, ausencias, configuración o copias de seguridad pertenecientes a otra.

Cada empresa dispone de:

- Identidad propia.
- Nombre comercial.
- `slug` único.
- Credenciales de acceso al terminal.
- Administradores propios.
- Empleados propios.
- Terminales propios.
- Plan y suscripción.
- Backups aislados.

### 3. Acceso de empresa y terminal compartido

El acceso de empresa está separado del login administrativo.

El flujo previsto es:

```text
Web pública
   ↓
Acceder
   ↓
Credenciales de empresa
   ↓
Terminal compartido de esa empresa
   ↓
Empleado selecciona identidad y modalidad
   ↓
Firma / verificación
   ↓
Entrada o salida
```

El terminal solo presenta empleados pertenecientes a la empresa activa.

### 4. Registro de jornada

El fichaje permite:

- Seleccionar empleado.
- Elegir modalidad de trabajo.
- Registrar entrada.
- Registrar salida.
- Utilizar fecha y hora del servidor.
- Incorporar firma digital mediante Canvas.
- Aplicar validaciones de secuencia.
- Impedir una salida sin entrada previa.
- Impedir entradas o salidas consecutivas incompatibles.
- Mantener trazabilidad del movimiento registrado.

### 5. WebAuthn y passkeys

MAHORATIME incorpora autenticación WebAuthn para reforzar la identidad en el proceso de fichaje.

El flujo implementado permite:

1. Autorizar desde administración el registro de una passkey.
2. Generar un enlace temporal de registro.
3. Registrar la credencial desde un dispositivo compatible.
4. Mantener credenciales WebAuthn asociadas al empleado.
5. Crear desafíos de fichaje desde un terminal compartido.
6. Mostrar un QR para continuar desde el móvil.
7. Autorizar el fichaje mediante passkey/biometría.
8. Consultar el estado del desafío desde el terminal.

La configuración depende de `WEBAUTHN_RP_ID`, `WEBAUTHN_RP_NAME` y `WEBAUTHN_ORIGIN`.

### 6. Gestión de empleados

El panel administrativo permite gestionar el ciclo de vida de los empleados:

- Alta.
- Edición.
- Activación y desactivación.
- Conservación del histórico.
- Gestión de passkeys.
- Asociación con información organizativa.
- Aplicación del límite de empleados definido por el plan contratado.

### 7. Jornadas

Los fichajes se transforman en jornadas consultables desde administración.

Se puede trabajar con:

- Fecha.
- Empleado.
- Entrada y salida.
- Modalidad.
- Tramos.
- Tiempo trabajado.
- Totales diarios.
- Filtros de consulta.

### 8. Incidencias y correcciones

El sistema identifica situaciones que requieren intervención administrativa, como jornadas abiertas.

Las correcciones permiten registrar información adicional y aplicar validaciones para evitar estados inconsistentes. Las acciones relevantes pueden quedar reflejadas en la trazabilidad del sistema.

### 9. Horarios y turnos

Cada empleado puede disponer de una planificación semanal con:

- Día de la semana.
- Hora de inicio.
- Hora de fin.
- Minutos de descanso.
- Día laborable o no laborable.

Esta información sirve como base para calcular el tiempo previsto de trabajo.

### 10. Vacaciones y ausencias

El módulo de ausencias permite:

- Crear solicitudes o registros de ausencia.
- Indicar tipo y motivo.
- Definir fechas de inicio y fin.
- Gestionar su estado.
- Aprobar o rechazar desde perfiles autorizados.
- Visualizarlas posteriormente en el calendario.

### 11. Calendario

La vista de calendario integra información temporal relevante de la organización, especialmente las ausencias registradas y aprobadas.

### 12. Organización

MAHORATIME incorpora estructura organizativa básica mediante:

- Centros de trabajo.
- Departamentos.
- Perfiles laborales de empleado.
- Código interno.
- Puesto.
- Fecha de alta.
- Asociación del empleado a centro y departamento.

### 13. Cumplimiento: previsto vs. trabajado

El módulo de cumplimiento compara la planificación con la actividad real registrada.

Permite obtener una visión de:

- Horas previstas.
- Horas trabajadas.
- Balance.
- Porcentaje de cumplimiento.
- Desglose por empleado.

### 14. Informes y exportación

La aplicación genera informes de actividad y permite exportar información en:

- CSV.
- Excel (`.xlsx`).
- PDF.

Los informes pueden trabajar con filtros de empleado, modalidad y fechas.

### 15. Auditoría

Existe un módulo específico de auditoría para registrar acciones administrativas relevantes, incluyendo referencias a la entidad afectada y detalles de la operación.

### 16. Equipo administrador

Cada tenant puede disponer de más de una cuenta administrativa con diferentes responsabilidades.

Los roles implementados son:

- `propietario`
- `administrador`
- `rrhh`
- `supervisor`
- `consulta`

Los permisos se aplican tanto en navegación como en backend para evitar depender únicamente de ocultar elementos de interfaz.

### 17. Backups

Existen dos conceptos diferenciados:

**Backup global:** orientado a recuperación técnica y administración de la plataforma.

**Backup de tenant:** orientado a la información de una empresa concreta y diseñado para evitar exponer la base de datos global a un cliente.

### 18. Command Center / Superadmin

MAHORATIME dispone de una zona global separada de la administración de cada empresa.

El acceso se realiza mediante:

```text
/mahora/login
```

Desde esta capa se gestionan elementos globales de la plataforma, entre ellos:

- Empresas.
- Detalle de empresas.
- Planes.
- Suscripciones.
- Estado de las suscripciones.
- Información comercial y operativa global.

Un Superadmin **no pertenece a un tenant** y su sesión se mantiene conceptualmente separada de la sesión administrativa de una empresa.

---

## Arquitectura multiempresa

MAHORATIME diferencia tres contextos principales.

### Capa pública

No requiere pertenecer a una empresa.

```text
/
/precios
/registro/<plan>
/registro/verificar/<token>
/checkout/<token>
/acceso
```

### Tenant

Representa a una empresa cliente.

```text
/e/<slug>
/admin/*
```

Las operaciones privadas se contextualizan mediante la empresa asociada a la sesión.

### Plataforma global

Reservada al propietario/operador de MAHORATIME.

```text
/mahora/login
/mahora/*
```

Esta separación evita convertir el panel de una empresa en el panel de control de toda la plataforma.

---

## Flujos principales

### Alta automática de una empresa

```text
Landing
  → Precios
  → Selección de plan
  → Registro de empresa
  → Verificación de correo
  → Checkout
  → Confirmación de pago
  → Aprovisionamiento
  → Suscripción activa
  → Empresa disponible
```

El aprovisionamiento crea los recursos necesarios para que la nueva organización pueda comenzar a trabajar sin intervención manual sobre la base de datos.

### Fichaje de empleado

```text
Acceso de empresa
  → Terminal de la empresa
  → Empleado
  → Modalidad
  → Firma
  → Entrada / salida
  → Verificación de identidad cuando corresponde
  → Registro persistente
```

### Administración de tenant

```text
Terminal
  → Administración
  → Login administrativo
  → Dashboard
  → Empleados / Jornadas / Horarios / Ausencias / Informes / ...
```

### Administración global

```text
/mahora/login
  → Command Center
  → Empresas / Planes / Suscripciones
```

---

## Roles y permisos

| Rol | Alcance general |
| --- | --- |
| Propietario | Control completo de la administración del tenant |
| Administrador | Gestión administrativa amplia |
| RRHH | Gestión operativa de personas; sin acceso a áreas técnicas sensibles como backups, explorador de datos o gestión del equipo administrador |
| Supervisor | Consulta y determinadas operaciones sobre incidencias/ausencias; configuración sensible restringida |
| Consulta | Perfil orientado a lectura; operaciones de escritura restringidas |
| Superadmin | Administración global de MAHORATIME; separado de los tenants |

Los permisos concretos se validan en servidor. La interfaz puede adaptar la navegación al rol, pero ocultar un enlace no constituye por sí mismo un mecanismo de autorización.

---

## Seguridad

El proyecto incorpora diferentes capas de seguridad y aislamiento:

- Hash de contraseñas.
- Sesiones Flask.
- Cookies `HttpOnly`.
- `SameSite=Lax`.
- Cookies `Secure` en configuración de producción.
- Expiración de sesión.
- Protección CSRF mediante Flask-WTF.
- Rate limiting mediante Flask-Limiter.
- Separación de credenciales de empresa y credenciales administrativas.
- Roles administrativos y comprobaciones de permisos en backend.
- Aislamiento multiempresa.
- WebAuthn/passkeys.
- Tokens temporales para determinados flujos.
- Recuperación de contraseña.
- Auditoría administrativa.
- Variables sensibles mediante `.env`.
- Páginas específicas para errores 403, 404 y 500.
- Backups de tenant separados del backup global.

> **Importante:** estas medidas forman parte del diseño técnico actual, pero no equivalen por sí solas a una certificación de seguridad, cumplimiento normativo o adecuación legal. Antes de una puesta en producción comercial debe realizarse una revisión específica de seguridad, protección de datos y obligaciones legales aplicables.

---

## Tecnologías

### Backend

- Python.
- Flask.
- Werkzeug.
- Jinja2.
- Flask-WTF.
- Flask-Limiter.
- python-dotenv.

### Identidad y seguridad

- WebAuthn.
- Passkeys.
- Cryptography / pyOpenSSL.
- QRCode.

### Frontend

- HTML5.
- CSS3.
- JavaScript vanilla.
- Jinja2.
- Canvas API para firma.
- Diseño responsive.

### Persistencia

- SQLite en la fase actual.

### Informes

- openpyxl.
- ReportLab.

### Servidor y acceso externo

- Waitress como servidor WSGI.
- Cloudflare Tunnel para exposición HTTPS del entorno actual.
- Dominio de aplicación: `app.mahoratime.es`.

### Desarrollo y calidad

- Git.
- GitHub.
- pytest.
- Visual Studio Code.

---

## Arquitectura técnica

El backend sigue una separación basada principalmente en **rutas + servicios + persistencia**, evitando concentrar toda la lógica de negocio en los controladores Flask.

```text
Navegador
   │
   ▼
Flask Routes / Blueprints
   │
   ├── validación HTTP / sesión / permisos
   │
   ▼
Services
   │
   ├── lógica de negocio
   ├── reglas multiempresa
   ├── aprovisionamiento
   ├── suscripciones
   └── cálculos y operaciones reutilizables
   │
   ▼
SQLite
```

La aplicación se crea mediante `create_app()` en `backend/__init__.py` y registra blueprints independientes para cada área funcional.

Entre los módulos principales se encuentran:

- `admin`
- `auth`
- `empleados`
- `fichajes`
- `jornadas`
- `incidencias`
- `informes`
- `terminal`
- `webauthn`
- `horarios`
- `ausencias`
- `calendario`
- `organizacion`
- `cumplimiento`
- `auditoria`
- `equipo_admin`
- `backups`
- `datos`
- `empresa_access`
- `publico`
- `superadmin`

---

## Modelo de datos

La base de datos ha evolucionado junto al producto. Entre las entidades principales se encuentran:

| Entidad | Responsabilidad |
| --- | --- |
| `empresas` | Tenants de MAHORATIME |
| `empleados` | Personas asociadas a una empresa |
| `fichajes` | Entradas y salidas registradas |
| `administradores` | Cuentas administrativas de tenant |
| `correcciones` | Correcciones administrativas de jornada |
| `terminales` | Terminales compartidos de cada empresa |
| Credenciales WebAuthn | Passkeys asociadas a empleados |
| Desafíos de fichaje | Autorizaciones temporales entre terminal y dispositivo |
| `planes` | Catálogo comercial y límites |
| `suscripciones` | Estado del servicio contratado por empresa |
| `registros_empresa` | Proceso comercial previo al aprovisionamiento |
| `verificaciones_email` | Verificación temporal durante el alta |
| `recuperaciones_admin` | Recuperación de acceso administrativo |
| `horarios_empleado` | Planificación semanal |
| `ausencias` | Vacaciones y otras ausencias |
| `centros_trabajo` | Centros de la organización |
| `departamentos` | Departamentos de la organización |
| `perfiles_empleado` | Información laboral adicional |
| `auditoria` | Trazabilidad de acciones |
| `accesos_empresa` | Credenciales de acceso al terminal empresarial |
| `superadministradores` | Cuentas globales de MAHORATIME |

Parte de la evolución del esquema se realiza de forma incremental desde servicios para mantener compatibilidad con bases existentes durante el desarrollo.

---

## Estructura del proyecto

```text
control_horario_reorganizado/
│
├── backend/
│   ├── routes/
│   │   ├── admin.py
│   │   ├── auditoria.py
│   │   ├── ausencias.py
│   │   ├── auth.py
│   │   ├── backups.py
│   │   ├── calendario.py
│   │   ├── cumplimiento.py
│   │   ├── datos.py
│   │   ├── empleados.py
│   │   ├── empresa_access.py
│   │   ├── equipo_admin.py
│   │   ├── fichajes.py
│   │   ├── horarios.py
│   │   ├── incidencias.py
│   │   ├── informes.py
│   │   ├── jornadas.py
│   │   ├── organizacion.py
│   │   ├── publico.py
│   │   ├── superadmin.py
│   │   ├── terminal.py
│   │   └── webauthn.py
│   │
│   ├── services/
│   │   ├── aprovisionamiento_service.py
│   │   ├── auditoria_service.py
│   │   ├── ausencias_service.py
│   │   ├── backup_service.py
│   │   ├── codigos_email_service.py
│   │   ├── cumplimiento_service.py
│   │   ├── email_service.py
│   │   ├── empresa_access_service.py
│   │   ├── empresa_service.py
│   │   ├── equipo_admin_service.py
│   │   ├── horarios_service.py
│   │   ├── identidad_service.py
│   │   ├── incidencias_service.py
│   │   ├── informes_service.py
│   │   ├── jornadas_service.py
│   │   ├── organizacion_service.py
│   │   ├── plan_service.py
│   │   ├── registro_service.py
│   │   ├── superadmin_service.py
│   │   ├── suscripcion_service.py
│   │   ├── tenant_backup_service.py
│   │   └── terminal_service.py
│   │
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── error_handlers.py
│   ├── extensions.py
│   └── logging_config.py
│
├── frontend/
│   ├── static/
│   │   ├── css/
│   │   ├── img/
│   │   └── js/
│   │
│   └── templates/
│       ├── publico/
│       ├── errors/
│       ├── base.html
│       ├── base_admin.html
│       ├── base_superadmin.html
│       └── ...
│
├── tests/
│   ├── conftest.py
│   └── test_*.py
│
├── scripts/
├── app.py
├── crear_db.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Instalación local

### Requisitos

- Python 3.x compatible con las dependencias del proyecto.
- Git.
- Navegador moderno.
- Para probar passkeys fuera de `localhost`, un origen HTTPS válido y configuración WebAuthn coherente con el dominio.

### 1. Clonar el repositorio

```bash
git clone https://github.com/MiguelAhijon/control_horario.git
cd control_horario
```

### 2. Crear el entorno virtual

#### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea temporalmente la activación de scripts:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

#### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

Crear un archivo `.env` en la raíz. Nunca debe subirse al repositorio.

Ejemplo de desarrollo:

```dotenv
APP_ENV=development
SECRET_KEY=cambia-esto-por-un-secreto-seguro

WEBAUTHN_RP_ID=localhost
WEBAUTHN_RP_NAME=MAHORATIME
WEBAUTHN_ORIGIN=http://localhost:5000
PUBLIC_BASE_URL=http://localhost:5000

MAIL_MODE=console
PAYMENT_MODE=simulated
```

Para un dominio HTTPS, `WEBAUTHN_RP_ID`, `WEBAUTHN_ORIGIN` y `PUBLIC_BASE_URL` deben ajustarse al dominio real.

### 5. Base de datos

El proyecto utiliza actualmente SQLite. La aplicación y sus servicios contienen lógica de creación/evolución de diferentes estructuras necesarias para el entorno de desarrollo.

Antes de ejecutar migraciones o cambios importantes sobre una base con datos reales, se recomienda realizar una copia de seguridad.

---

## Configuración

### Variables principales

| Variable | Uso |
| --- | --- |
| `APP_ENV` | Selecciona configuración `development` o `production` |
| `SECRET_KEY` | Firma y seguridad de sesión Flask |
| `WEBAUTHN_RP_ID` | Relying Party ID de WebAuthn |
| `WEBAUTHN_RP_NAME` | Nombre mostrado por WebAuthn |
| `WEBAUTHN_ORIGIN` | Origen autorizado para WebAuthn |
| `PUBLIC_BASE_URL` | URL pública utilizada por flujos móviles/QR |
| `MAIL_MODE` | Modo de envío de correo |
| `MAIL_FROM` | Remitente de correo |
| `SMTP_HOST` | Servidor SMTP cuando se utilice correo real |
| `SMTP_PORT` | Puerto SMTP |
| `SMTP_USER` | Usuario SMTP |
| `SMTP_PASSWORD` | Contraseña SMTP |
| `SMTP_USE_TLS` | Uso de TLS en SMTP |
| `PAYMENT_MODE` | Modo de pago; actualmente se usa `simulated` durante desarrollo |

No deben almacenarse secretos reales en el código fuente, README, commits o archivos versionados.

---

## Ejecución

### Servidor Flask de desarrollo

```bash
python app.py
```

### Waitress

En el entorno actual se utiliza Waitress:

```powershell
waitress-serve --listen=127.0.0.1:5000 app:app
```

La aplicación queda disponible localmente en:

```text
http://127.0.0.1:5000
```

### Puntos de entrada principales

| Ruta | Función |
| --- | --- |
| `/` | Landing pública MAHORATIME |
| `/precios` | Planes públicos |
| `/acceso` | Acceso de empresa al terminal |
| `/e/<slug>` | Terminal de fichaje del tenant |
| `/admin/login` | Login administrativo del tenant |
| `/admin` | Dashboard administrativo |
| `/mahora/login` | Login global Superadmin |
| `/mahora` | Command Center global |

---

## Pruebas

El proyecto utiliza `pytest` y dispone de pruebas para diferentes áreas, entre ellas:

- Autenticación.
- Backups.
- Inicialización de base de datos.
- Exploración de datos.
- Empleados.
- Servicios de empresa.
- Manejadores de errores.
- Fichajes.
- Identidad.
- Incidencias.
- Informes.
- Jornadas.
- Superadmin.
- Terminales.
- Servicios de terminal.

Para ejecutar toda la suite:

```bash
pytest -q
```

Para trabajar más rápido durante el desarrollo es preferible ejecutar primero el módulo afectado, por ejemplo:

```bash
pytest -q tests/test_terminal.py
```

### Último checkpoint funcional conocido

En el último checkpoint completo previo a los cambios visuales más recientes se verificaron:

```text
289 passed
0 failed
```

Los cambios posteriores de frontend deben volver a validarse antes de considerar un nuevo checkpoint estable. No se debe interpretar el dato anterior como una garantía sobre modificaciones aún no sometidas a la suite completa.

---

## Despliegue actual

El entorno actual utiliza:

```text
Navegador
   ↓ HTTPS
app.mahoratime.es
   ↓
Cloudflare Tunnel
   ↓
Waitress
   ↓
Flask
   ↓
SQLite
```

Esta arquitectura resulta adecuada para desarrollo, demostración y evolución del producto. Antes de una explotación comercial a escala deben evaluarse, entre otros puntos:

- Base de datos de producción, previsiblemente PostgreSQL u otra alternativa adecuada al crecimiento esperado.
- Gestión de migraciones formal.
- Almacenamiento externo de backups.
- Monitorización y alertas.
- Gestión centralizada de secretos.
- Política de logs.
- Alta disponibilidad según necesidades.
- Pipeline de despliegue.
- Revisión de seguridad.
- Revisión legal y de protección de datos.

---

## Backups

La aplicación crea y gestiona copias de seguridad como parte de su estrategia de fiabilidad.

Al iniciar la aplicación fuera del modo de pruebas puede ejecutarse el mecanismo de backup automático global, incluyendo su política de retención.

Además, la plataforma dispone de backups orientados al tenant para que las operaciones de una empresa no impliquen entregar o exponer la base de datos global de MAHORATIME.

### Principio de seguridad

Una restauración de backup es una operación crítica. En producción debe reforzarse con:

- Validación estricta de pertenencia a empresa.
- Copia de emergencia previa a restauración.
- Operación transaccional cuando sea posible.
- Registro de auditoría.
- Backups externos cifrados.
- Retención definida.
- Pruebas periódicas de restauración.

---

## Roadmap

### Fase actual — cierre funcional y experiencia visual

- [x] Fichaje de entrada/salida.
- [x] Firma digital.
- [x] Panel administrativo.
- [x] Gestión de empleados.
- [x] Jornadas e incidencias.
- [x] Informes y exportaciones.
- [x] Multiempresa.
- [x] Terminales por tenant.
- [x] WebAuthn/passkeys.
- [x] Backups globales y por tenant.
- [x] Planes y suscripciones.
- [x] Alta automática de empresas.
- [x] Horarios.
- [x] Ausencias.
- [x] Calendario.
- [x] Organización.
- [x] Cumplimiento previsto vs. trabajado.
- [x] Auditoría.
- [x] Roles administrativos.
- [x] Command Center global.
- [ ] Unificación visual premium de todo el frontend.
- [ ] Revisión responsive completa.
- [ ] Nuevo checkpoint integral de pruebas tras cerrar frontend.

### Producción SaaS

- [ ] Proveedor real de email transaccional.
- [ ] Pasarela de pago real.
- [ ] Webhooks de pago como fuente de verdad.
- [ ] Renovaciones y pagos fallidos.
- [ ] Cancelaciones comerciales completas.
- [ ] Facturación.
- [ ] Gestión de secretos de producción.
- [ ] Backups externos cifrados.
- [ ] Observabilidad y monitorización.
- [ ] Estrategia formal de migraciones.
- [ ] Evaluación/migración de SQLite a una base de datos de producción.
- [ ] Auditoría de seguridad.
- [ ] Revisión RGPD y legal.

### Evolución de producto

- [ ] Aplicación iOS.
- [ ] Aplicación Android.
- [ ] Notificaciones.
- [ ] Analítica avanzada.
- [ ] Mayor automatización de RRHH.
- [ ] Nuevas capacidades según feedback de clientes.

---

## Origen y evolución

MAHORATIME comenzó como un proyecto de prácticas orientado a resolver una necesidad concreta: disponer de una aplicación web sencilla para registrar las entradas y salidas de los empleados.

La primera versión utilizaba Flask, SQLite, HTML, CSS y JavaScript e incorporaba selección de empleado, fichaje, firma digital y un panel básico de administración.

A partir de esa base el proyecto fue creciendo de forma incremental:

```text
Control horario interno
        ↓
Seguridad y administración
        ↓
Passkeys y terminal compartido
        ↓
Arquitectura multiempresa
        ↓
Planes y suscripciones
        ↓
Contratación y aprovisionamiento automático
        ↓
Gestión operativa de RRHH
        ↓
Command Center global
        ↓
MAHORATIME SaaS
```

Esta evolución explica por qué el repositorio contiene tanto funcionalidades operativas maduras como áreas todavía en transición hacia una arquitectura y experiencia de producto definitivas.

---

## Autoría

Proyecto desarrollado como parte de un proceso de aprendizaje y evolución profesional en desarrollo de software, arquitectura web y construcción de producto SaaS.

**MAHORATIME** — Control horario para equipos que avanzan.

---

### Nota sobre el estado del repositorio

Este README documenta el estado funcional conocido del proyecto en **octubre de 2026**. MAHORATIME continúa en desarrollo activo, por lo que determinadas pantallas, integraciones, esquemas y decisiones de infraestructura pueden evolucionar antes de una versión de producción.
