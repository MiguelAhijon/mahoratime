# MAHORATIME — Frontend closure checkpoint

Version visual: 2026.10 / asset version 20261026.3.

## Recorrido manual obligatorio

1. Web pública: `/` → Producto → Seguridad → Precios → Acceder.
2. Contratación: Precios → Registro → verificación → checkout → activación (usar entorno simulado actual).
3. Empresa: `/acceso` → terminal de empresa → Administración → login → recuperación de contraseña.
4. Terminal: empleado → modalidad → firma → entrada/salida → flujo QR/passkey.
5. Tenant admin: Dashboard, Empleados, Registros, Jornadas, Horarios, Vacaciones, Calendario, Incidencias, Previsto vs trabajado, Informes, Auditoría, Organización, Equipo administrador, Seguridad, Backups y Explorador de datos.
6. Roles: RRHH no debe acceder a Backups ni Equipo administrador.
7. Superadmin: `/mahora/login` → Empresas → detalle → Planes → Suscripciones → detalle → web pública.
8. Suscripción: cancelar empresa de prueba → acceso bloqueado; reactivar → acceso restaurado.
9. Multiempresa: confirmar que una empresa no ve empleados/datos de otra.

## Responsive

Revisar en DevTools: 375x812, 430x932, 768x1024, 1366x768 y 1920x1080. Confirmar: sin scroll horizontal global, navegación usable, tablas con scroll interno, formularios a una columna en móvil y botones accesibles.

## Tests

Durante correcciones: ejecutar tests dirigidos del módulo afectado. Al cerrar el recorrido manual ejecutar `pytest -q`. El último checkpoint previo al cierre visual fue 289 tests superados; no considerar este cierre validado hasta volver a ejecutar la suite completa.
