import os
from pathlib import Path

from flask import Flask, redirect, render_template, request, session, send_from_directory

from backend.config import (
    DevelopmentConfig,
    ProductionConfig,
)
from backend.database import conectar_db
from backend.error_handlers import (
    registrar_manejadores_errores,
)
from backend.extensions import csrf, limiter
from backend.logging_config import configurar_logging

from backend.routes.admin import admin_bp
from backend.routes.auth import auth_bp
from backend.routes.cuenta import cuenta_bp
from backend.routes.backups import backups_bp
from backend.routes.datos import datos_bp
from backend.routes.documentos import documentos_bp
from backend.routes.empleado_portal import empleado_portal_bp
from backend.routes.empleados import empleados_bp
from backend.routes.empresa_access import empresa_access_bp
from backend.routes.fichajes import fichajes_bp
from backend.routes.incidencias import incidencias_bp
from backend.routes.informes import informes_bp
from backend.routes.jornadas import jornadas_bp
from backend.routes.horarios import horarios_bp
from backend.routes.ausencias import ausencias_bp
from backend.routes.auditoria import auditoria_bp
from backend.routes.organizacion import organizacion_bp
from backend.routes.cumplimiento import cumplimiento_bp
from backend.routes.equipo_admin import equipo_admin_bp
from backend.routes.calendario import calendario_bp
from backend.routes.publico import publico_bp
from backend.routes.terminal import terminal_bp
from backend.routes.webauthn import webauthn_bp

from backend.routes.superadmin import (
    crear_superadmin_command,
    superadmin_bp,
)

from backend.services.backup_service import (
    ejecutar_backup_automatico,
)
from backend.services.empresa_service import (
    obtener_empresa_activa_por_id,
)
from backend.services.suscripcion_service import obtener_estado_empresa
from backend.services.equipo_admin_service import asegurar_estructura as asegurar_equipo_admin, rol_actual


def create_app(testing=False):

    base_dir = (
        Path(__file__)
        .resolve()
        .parent
        .parent
    )

    app = Flask(
        __name__,
        template_folder=str(
            base_dir
            / "frontend"
            / "templates"
        ),
        static_folder=str(
            base_dir
            / "frontend"
            / "static"
        ),
        static_url_path="/static",
    )

    entorno = os.environ.get(
        "APP_ENV",
        "development",
    ).lower()

    if entorno == "production":
        app.config.from_object(
            ProductionConfig
        )
    else:
        app.config.from_object(
            DevelopmentConfig
        )

    if testing:
        app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            RATELIMIT_ENABLED=False,
        )

    configurar_logging(
        app,
        base_dir,
    )

    if not testing:
        app.logger.info(
            "Aplicación iniciada."
        )

    csrf.init_app(app)
    limiter.init_app(app)

    @app.before_request
    def preparar_roles_y_permisos():
        """Inicializa roles y aplica permisos básicos por perfil administrativo."""
        empresa_id = session.get("empresa_id")
        admin_id = session.get("admin_id")
        if not empresa_id or not admin_id:
            return None
        con = conectar_db()
        try:
            asegurar_equipo_admin(con)
            fila = rol_actual(con, admin_id, empresa_id)
            con.commit()
        finally:
            con.close()
        if not fila or not fila[1]:
            session.clear()
            return redirect("/admin/login")
        rol = fila[0]
        session["admin_rol"] = rol
        ruta = request.path or ""
        if rol in ("propietario", "administrador"):
            return None
        # RRHH gestiona personas y operación, pero no backups, datos técnicos ni equipo administrador.
        if rol == "rrhh":
            if ruta.startswith(("/admin/backups", "/admin/datos", "/admin/equipo")):
                return redirect("/admin")
            return None
        # Supervisor puede consultar y resolver incidencias/ausencias, sin configuración sensible.
        if rol == "supervisor":
            bloqueadas=("/admin/backups","/admin/datos","/admin/equipo","/admin/organizacion","/admin/cambiar-password","/admin/documentos")
            if ruta.startswith(bloqueadas): return redirect("/admin")
            if request.method not in ("GET","HEAD") and not ruta.startswith(("/admin/incidencias","/admin/ausencias")):
                return redirect("/admin")
            return None
        # Consulta es estrictamente lectura.
        if rol == "consulta" and request.method not in ("GET","HEAD"):
            return redirect("/admin")
        if rol == "consulta" and ruta.startswith(("/admin/backups","/admin/datos","/admin/equipo","/admin/organizacion","/admin/cambiar-password","/admin/documentos")):
            return redirect("/admin")
        return None

    @app.before_request
    def bloquear_tenant_sin_suscripcion():
        """
        Corta también sesiones ya abiertas cuando la suscripción deja de estar activa.
        Las rutas públicas y el Command Center global quedan fuera de este control.
        """
        ruta = request.path or ""
        if (
            ruta.startswith("/static/")
            or ruta.startswith("/mahora")
            or ruta.startswith("/acceso")
            or ruta.startswith("/cuenta")
            or ruta.startswith("/precios")
            or ruta.startswith("/contratar")
            or ruta == "/"
        ):
            return None

        empresa_id = (session.get("empresa_id") or session.get("terminal_empresa_id") or session.get("portal_empresa_id") or session.get("empleado_empresa_id"))
        if empresa_id is None:
            return None

        conexion = conectar_db()
        try:
            estado = obtener_estado_empresa(conexion, empresa_id)
        finally:
            conexion.close()

        if estado["activa"]:
            return None

        session.clear()
        return redirect("/acceso?estado=suscripcion")

    @app.context_processor
    def inyectar_empresa_actual():
        """
        Expone la empresa del administrador autenticado.
        El superadministrador global no pertenece a un tenant.
        """

        empresa_id = session.get(
            "empresa_id"
        )

        if empresa_id is None:
            return {
                "empresa_actual": None,
            }

        conexion = conectar_db()

        try:
            empresa = (
                obtener_empresa_activa_por_id(
                    conexion,
                    empresa_id,
                )
            )
            estado_plan = (
                obtener_estado_empresa(conexion, empresa_id)
                if empresa is not None
                else None
            )
        finally:
            conexion.close()

        if empresa is None:
            return {
                "empresa_actual": None,
            }

        return {
            "empresa_actual": {
                "id": empresa[0],
                "nombre": empresa[1],
                "nombre_comercial": (empresa[2] or empresa[1]),
                "slug": empresa[3],
                "pais": empresa[4],
                "zona_horaria": empresa[5],
            },
            "estado_plan_actual": estado_plan,
        }

    @app.route("/manifest.webmanifest")
    def manifest_pwa():
        return send_from_directory(app.static_folder, "manifest.webmanifest", mimetype="application/manifest+json")

    @app.route("/sw.js")
    def service_worker_pwa():
        respuesta = send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")
        respuesta.headers["Service-Worker-Allowed"] = "/"
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta

    @app.route("/")
    def inicio_mahoratime():
        """
        La raíz pública de la aplicación pertenece a MAHORATIME.

        El terminal de fichaje de cada cliente vive únicamente bajo
        /e/<slug>, evitando que una empresa concreta se convierta en
        la portada global del producto.
        """
        conexion = conectar_db()
        try:
            from backend.services.plan_service import obtener_planes_publicos
            planes = obtener_planes_publicos(conexion)
        finally:
            conexion.close()

        return render_template(
            "publico/landing.html",
            planes=planes,
        )

    app.register_blueprint(fichajes_bp)
    app.register_blueprint(empresa_access_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(cuenta_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(empleados_bp)
    app.register_blueprint(jornadas_bp)
    app.register_blueprint(horarios_bp)
    app.register_blueprint(ausencias_bp)
    app.register_blueprint(auditoria_bp)
    app.register_blueprint(organizacion_bp)
    app.register_blueprint(cumplimiento_bp)
    app.register_blueprint(equipo_admin_bp)
    app.register_blueprint(calendario_bp)
    app.register_blueprint(incidencias_bp)
    app.register_blueprint(informes_bp)
    app.register_blueprint(backups_bp)
    app.register_blueprint(datos_bp)
    app.register_blueprint(documentos_bp)
    app.register_blueprint(empleado_portal_bp)
    app.register_blueprint(webauthn_bp)
    app.register_blueprint(terminal_bp)
    app.register_blueprint(publico_bp)
    app.register_blueprint(superadmin_bp)

    app.cli.add_command(
        crear_superadmin_command
    )

    registrar_manejadores_errores(
        app
    )

    if not testing:
        try:
            resultado_backup = (
                ejecutar_backup_automatico()
            )

            backup_creado = (
                resultado_backup[
                    "backup_creado"
                ]
            )

            if backup_creado is not None:
                app.logger.info(
                    "Backup automático creado "
                    "correctamente: %s",
                    backup_creado.name,
                )
            else:
                app.logger.info(
                    "Ya existe una copia "
                    "automática de hoy."
                )

            eliminados = (
                resultado_backup[
                    "backups_eliminados"
                ]
            )

            if eliminados > 0:
                app.logger.info(
                    "%s copia(s) automática(s) "
                    "antigua(s) eliminada(s).",
                    eliminados,
                )

        except Exception:
            app.logger.exception(
                "Error al crear la copia "
                "de seguridad automática."
            )

    return app
