MAHORATIME UNIFIED DESIGN V3

Este paquete parte del frontend que subiste antes del rediseño y lo sustituye completo.

CAMBIOS IMPORTANTES
- Nueva dirección visual inspirada en la composición editorial/colorida de la referencia,
  sin copiarla.
- Se elimina el aspecto morado SaaS como lenguaje principal.
- Landing, precios, contratación y acceso de empresa comparten la misma identidad.
- El botón "Empezar" abre la página real de planes.
- Cada botón "Elegir <plan>" de la landing y de Precios abre el registro real del plan
  usando publico.registro(codigo_plan=plan[2]).
- No se cambian nombres de inputs, métodos de formularios, rutas backend ni base de datos.
- Terminal, administración, login y Command Center reciben la misma paleta/tokens de marca,
  manteniendo su estructura y lógica.
- Se sustituyen restos visibles de MAHORA por MAHORATIME.

INSTALACIÓN
1. Haz copia de tu frontend actual.
2. Sustituye la carpeta frontend COMPLETA por la de este ZIP.
3. Reinicia Waitress.
4. Ctrl+F5.
5. Prueba:
   / -> Empezar -> plan -> Elegir plan -> registro -> verificación -> checkout.
   /acceso -> terminal -> Administración.
6. No hagas commit hasta validar el recorrido.
