# MAIS Control Horario

Sistema web de control horario desarrollado para gestionar el registro de jornada de los empleados de una empresa de forma sencilla, segura y centralizada.

La aplicación permite registrar entradas y salidas, identificar la modalidad de trabajo, incorporar firma digital, consultar jornadas, detectar incidencias, realizar correcciones administrativas con trazabilidad y generar informes exportables.

> Estado actual: **v1.2 — Aplicación funcional con panel administrativo y sistema de seguridad**

---

## Descripción

**MAIS Control Horario** nace como una aplicación interna para digitalizar el registro de jornada de los empleados.

El sistema está diseñado para funcionar desde un equipo de la empresa desde el que cada trabajador puede seleccionar su usuario y registrar su entrada o salida.

Además del fichaje, dispone de un área privada de administración desde la que se puede consultar y gestionar la información registrada.

El proyecto se está desarrollando de forma incremental, priorizando primero la funcionalidad, posteriormente la seguridad y finalmente la experiencia de usuario, mantenibilidad y preparación para producción.

---

## Funcionalidades actuales

### Registro de jornada

- Selección del empleado.
- Registro de entrada.
- Registro de salida.
- Fecha y hora obtenidas desde el servidor.
- Firma digital obligatoria mediante `canvas`.
- Modalidad de trabajo:
  - Presencial.
  - Teletrabajo.
- Control del estado actual del empleado.
- Prevención de entradas consecutivas.
- Prevención de salidas consecutivas.
- Imposibilidad de registrar una salida sin una entrada previa.

### Gestión de empleados

El área administrativa permite:

- Crear empleados.
- Editar empleados.
- Activar empleados.
- Desactivar empleados.
- Mantener el histórico de empleados desactivados sin eliminar sus registros.

Los empleados inactivos dejan de estar disponibles para nuevos fichajes, pero sus datos históricos se conservan.

### Jornadas

El sistema transforma los fichajes de entrada y salida en jornadas de trabajo que permiten consultar:

- Empleado.
- Fecha.
- Hora de entrada.
- Hora de salida.
- Modalidad.
- Tiempo trabajado.
- Número de tramos.
- Tiempo total diario.

También pueden aplicarse filtros por:

- Empleado.
- Modalidad.
- Fecha inicial.
- Fecha final.

### Incidencias

El sistema detecta jornadas que permanecen abiertas por no haberse registrado una salida.

Desde el área administrativa es posible registrar una salida manual indicando:

- Fecha.
- Hora.
- Motivo de la corrección.

Las correcciones realizadas quedan almacenadas en un historial de auditoría.

Se aplican validaciones para impedir, entre otros casos:

- Salidas anteriores a la entrada.
- Salidas futuras.
- Jornadas de duración no válida.
- Correcciones sobre jornadas que ya no están abiertas.

### Informes

El módulo de informes permite analizar la actividad registrada mediante:

- Días trabajados.
- Tiempo total.
- Media diaria.
- Número de tramos.
- Tiempo presencial.
- Tiempo en teletrabajo.
- Resumen por empleado.
- Detalle completo de jornadas.

Los informes pueden filtrarse por empleado, modalidad y rango de fechas.

### Exportación

Los datos pueden exportarse en:

- CSV
- Excel (`.xlsx`)
- PDF

Las exportaciones respetan los filtros seleccionados en el informe.

---

## Seguridad

La aplicación incorpora diferentes medidas de seguridad:

- Contraseñas almacenadas mediante hash.
- Autenticación para el área administrativa.
- Sesiones protegidas.
- Cookies `HttpOnly`.
- Política `SameSite`.
- Expiración de sesiones.
- Protección CSRF en operaciones sensibles.
- Limitación de intentos de inicio de sesión.
- Cambio seguro de contraseña.
- Validación de la contraseña actual.
- Cierre de sesión mediante petición `POST`.
- Variables sensibles almacenadas fuera del código mediante `.env`.
- Separación entre configuración de desarrollo y ejecución de producción.

El archivo `.env` no debe almacenarse en el repositorio.

---

## Tecnologías utilizadas

### Backend

- Python
- Flask
- Werkzeug
- Flask-WTF
- Flask-Limiter

### Frontend

- HTML5
- CSS3
- JavaScript
- Jinja2
- Canvas API

### Base de datos

- SQLite

### Informes

- openpyxl
- ReportLab

### Servidor

- Servidor de desarrollo de Flask
- Waitress para ejecución en un entorno de producción compatible

### Herramientas

- Visual Studio Code
- Git
- GitHub
- DB Browser for SQLite

---

## Arquitectura del proyecto

El proyecto está organizado separando las diferentes responsabilidades de la aplicación:

```text
control_horario_reorganizado/
│
├── backend/
│   │
│   ├── routes/
│   │   ├── admin.py
│   │   ├── auth.py
│   │   ├── empleados.py
│   │   ├── fichajes.py
│   │   ├── jornadas.py
│   │   ├── incidencias.py
│   │   └── informes.py
│   │
│   ├── services/
│   │   ├── jornadas_service.py
│   │   ├── incidencias_service.py
│   │   └── informes_service.py
│   │
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   └── extensions.py
│
├── frontend/
│   │
│   ├── static/
│   │   ├── css/
│   │   └── js/
│   │
│   └── templates/
│
├── app.py
├── requirements.txt
├── .gitignore
└── README.md
```

### `routes`

Contiene los endpoints HTTP y gestiona la comunicación entre las peticiones del usuario y la lógica de la aplicación.

### `services`

Contiene lógica de negocio reutilizable, evitando concentrar toda la funcionalidad dentro de las rutas Flask.

### `templates`

Contiene las vistas HTML renderizadas mediante Jinja2.

### `static`

Contiene los recursos estáticos utilizados por el frontend, principalmente CSS y JavaScript.

---

## Base de datos

Actualmente se utiliza **SQLite** como sistema de almacenamiento.

Las principales entidades son:

### `empleados`

Almacena los trabajadores registrados en el sistema y su estado.

### `fichajes`

Contiene los movimientos de entrada y salida, incluyendo:

- Empleado.
- Tipo de movimiento.
- Fecha.
- Hora.
- Fecha y hora completa.
- Modalidad.
- Firma.

### `administradores`

Gestiona las cuentas con acceso al área privada de administración.

Las contraseñas no se almacenan en texto plano.

### `correcciones`

Mantiene la trazabilidad de las modificaciones administrativas realizadas sobre los registros.

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd control_horario_reorganizado
```

### 2. Crear un entorno virtual

En Windows:

```powershell
python -m venv .venv
```

### 3. Activar el entorno

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Instalar dependencias

```powershell
pip install -r requirements.txt
```

---

## Configuración

La aplicación utiliza variables de entorno para evitar almacenar información sensible directamente en el código.

Debe existir un archivo:

```text
.env
```

con la configuración necesaria para la instalación.

Por seguridad:

```text
.env
```

está excluido del control de versiones mediante `.gitignore`.

Cada instalación debe utilizar sus propios valores y claves privadas.

---

## Ejecución en desarrollo

Con el entorno virtual activado:

```powershell
python app.py
```

La aplicación estará disponible en la dirección indicada por Flask en la terminal.

---

## Ejecución con Waitress

Para probar la aplicación utilizando un servidor WSGI:

```powershell
waitress-serve --call app:create_app
```

> El comando concreto de despliegue puede variar conforme evolucione la configuración de producción del proyecto.

---

## Flujo de funcionamiento

Un flujo habitual de uso es:

```text
Empleado
   │
   ▼
Selecciona su usuario
   │
   ▼
Selecciona modalidad
   │
   ▼
Firma
   │
   ▼
Registra entrada
   │
   ▼
Trabaja
   │
   ▼
Firma
   │
   ▼
Registra salida
   │
   ▼
Se genera la jornada
   │
   ▼
Administración
   │
   ├── Registros
   ├── Empleados
   ├── Jornadas
   ├── Incidencias
   └── Informes
```

---

## Panel de administración

El área administrativa está protegida mediante autenticación y actualmente dispone de los siguientes módulos:

| Módulo | Función |
|---|---|
| Registros | Consulta de fichajes realizados |
| Empleados | Gestión del personal |
| Jornadas | Consulta y cálculo de jornadas |
| Incidencias | Detección y corrección de jornadas abiertas |
| Informes | Análisis y exportación de información |
| Seguridad | Gestión de credenciales administrativas |

---

## Estado del proyecto

### v1.0 — Backend funcional

- Registro de entradas y salidas.
- Firma digital.
- SQLite.
- Administración.
- Gestión de empleados.
- Jornadas.
- Incidencias.
- Informes.

### v1.1 — Seguridad

- Variables de entorno.
- Protección CSRF.
- Seguridad de sesiones.
- Hash de contraseñas.
- Limitación de intentos de login.
- Cambio de contraseña.
- Configuración para ejecución mediante servidor WSGI.

### v1.2 — Frontend administrativo

- Nueva interfaz de fichaje.
- Rediseño del login.
- Sistema visual administrativo.
- Registros.
- Gestión de empleados.
- Jornadas.
- Incidencias.
- Informes.
- Seguridad.
- Diseño responsive inicial.

---

## Roadmap

El desarrollo continuará de forma incremental.

### Interfaz premium

- Identidad visual definitiva de MAIS Informática.
- Integración del logotipo.
- Iconografía SVG.
- Dashboard administrativo.
- Visualización mediante gráficas.
- Mejora de tablas y filtros.
- Microinteracciones.
- Mejora de experiencia de fichaje.
- Soporte táctil mejorado para la firma.
- Responsive avanzado.
- Accesibilidad.
- Páginas de error personalizadas.

### Calidad y fiabilidad

- Tests automatizados.
- Validaciones adicionales.
- Logging.
- Gestión centralizada de errores.
- Auditoría ampliada.
- Limpieza y documentación del código.

### Copias de seguridad

Está prevista la incorporación de un sistema específico de protección de los datos del registro horario:

- Copias de seguridad automáticas.
- Histórico de copias.
- Política de retención.
- Verificación de las copias.
- Restauración de la base de datos.
- Pruebas de recuperación.

Git no se utilizará como sistema de copia de seguridad de los fichajes.

### Evolución futura

Entre las posibles ampliaciones se encuentran:

- Roles y permisos.
- Gestión de administradores.
- Recuperación de contraseña.
- Configuración de empresa.
- Horarios y calendarios.
- Vacaciones y ausencias.
- Gestión de horas extraordinarias.
- Centros de trabajo.
- Notificaciones.
- PostgreSQL.
- API.
- Arquitectura multiempresa.
- Preparación para despliegue escalable.

---

## Principios del proyecto

El desarrollo sigue cuatro objetivos principales:

**Fiabilidad**  
Los registros horarios deben mantenerse íntegros y ser trazables.

**Seguridad**  
Las funciones administrativas y los datos sensibles deben permanecer protegidos.

**Usabilidad**  
El fichaje diario debe poder realizarse de forma rápida y sencilla.

**Mantenibilidad**  
La arquitectura debe permitir incorporar nuevas funcionalidades sin convertir el proyecto en una aplicación monolítica difícil de mantener.

---

## Desarrollo

Proyecto desarrollado de forma incremental utilizando Git para el control de versiones.

Cada versión representa un punto estable del desarrollo antes de incorporar cambios estructurales importantes.

```text
v1.0  Backend funcional
  │
  ▼
v1.1  Seguridad
  │
  ▼
v1.2  Frontend administrativo
  │
  ▼
      Interfaz premium
  │
  ▼
v1.3  Calidad y fiabilidad
  │
  ▼
v2.0  Preparación avanzada para producción
```

---

## Autor

**Miguel Ahijón Hormigos**

Proyecto desarrollado durante el periodo de prácticas en **Informática Mais SL**.

---

## Aviso

El proyecto se encuentra actualmente en desarrollo.

Aunque dispone de múltiples medidas de seguridad y funcionalidades operativas, las versiones actuales no deben considerarse todavía una solución comercial preparada para producción sin completar las fases de pruebas, copias de seguridad, revisión de seguridad, despliegue y cumplimiento normativo previstas en el roadmap.
