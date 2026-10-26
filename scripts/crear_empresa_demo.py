import getpass
from backend.database import conectar_db
from backend.services.registro_service import crear_registro_empresa
from backend.services.aprovisionamiento_service import aprovisionar_registro_pagado
from backend.services.plan_service import asegurar_estructura_planes


def main():
    c=conectar_db()
    try:
        asegurar_estructura_planes(c)
        plan=c.execute("SELECT id,nombre FROM planes WHERE activo=1 ORDER BY id LIMIT 1").fetchone()
        if plan is None: raise RuntimeError("Primero crea al menos un plan activo desde el Superadmin.")
        print(f"Plan usado: {plan[1]}")
        terminal_email=input("Correo acceso terminal demo: ").strip()
        terminal_password=getpass.getpass("Contraseña terminal (mín. 10): ")
        admin_email=input("Correo administrador demo: ").strip()
        admin_usuario=input("Usuario administrador demo: ").strip()
        admin_password=getpass.getpass("Contraseña administrador (mín. 10): ")
        rid=crear_registro_empresa(c,plan[0],"Responsable","Demo",admin_email,None,"Empresa Demo 2","Empresa Demo 2 S.L.","DEMO00002","ES","Europe/Madrid",5,terminal_email,terminal_password,admin_email,admin_usuario,admin_password,"mensual")
        empresa_id=aprovisionar_registro_pagado(c,rid,"demo-local")
        c.commit()
        c.execute("INSERT INTO empleados(nombre,activo,empresa_id) VALUES('Empleado Demo Uno',1,?)",(empresa_id,))
        c.execute("INSERT INTO empleados(nombre,activo,empresa_id) VALUES('Empleado Demo Dos',1,?)",(empresa_id,))
        c.commit()
        print(f"Empresa Demo 2 creada. empresa_id={empresa_id}")
        print("Ya puedes entrar por /acceso con el correo del terminal que acabas de indicar.")
    except Exception:
        c.rollback(); raise
    finally: c.close()

if __name__=='__main__': main()
