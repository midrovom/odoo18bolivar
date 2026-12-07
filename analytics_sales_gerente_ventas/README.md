# Analytics Sales — Gerente de ventas (Odoo 18)

Complemento independiente del módulo **analytics_sales 18.0.1.1.94**.

## Acceso y alcance

- Agrega el rol **Gerente de ventas** en Analytics Sales → Administración → Usuarios y permisos.
- Solo un Administrador de Analytics Sales puede crear o editar perfiles y asignar locales `nlocal`.
- El gerente ve **solo los locales que tiene asignados** dentro de la compañía activa; las consultas de ventas y costos se verifican desde el backend.
- Muestra los indicadores de venta, costos, utilidad, margen, rentabilidad por marca y comparativo de locales autorizados.
- Mantiene el gráfico Tipoventa y considera DC como documento de venta FA según el módulo principal.
- No se le concede el grupo Administrador, ni permisos de escritura sobre configuraciones, metas o APIs.
- No aparecen menús de Administración ni botones de sincronización/importación; no se le entregan datos globales de bodegas.

## Instalación

1. Conservar instalada la versión **analytics_sales 18.0.1.1.94**.
2. Colocar esta carpeta como otro addon (junto al módulo principal) en `addons_path`.
3. Reiniciar Odoo, actualizar la lista de aplicaciones e instalar **Analytics Sales - Gerente de Ventas**.
4. Con un administrador de Analytics Sales, abrir **Administración → Usuarios y permisos**.
5. Crear o editar el perfil para la compañía seleccionada, elegir **Gerente de ventas** y agregar uno o más locales.
6. Abrir sesión con ese usuario y consultar **Panel comercial**.

El grupo técnico `Analytics Sales / Gerente de ventas` se asigna automáticamente desde el perfil.
No asignar adicionalmente `Analytics Sales / Administrador` al mismo usuario.

## Validación

Incluye tests de Odoo que comprueban el alcance por local, costos/rentabilidad y prohibición de accesos de administración.
La prueba funcional debe realizarse en una instancia real de Odoo 18.


## Corrección 18.0.1.0.1

- Compatible con herencia de vistas en Odoo 18: la extensión del formulario de Usuarios y permisos se ancla al campo técnico `local_ids` en lugar del atributo traducible `string`.
- Sin modificaciones a las reglas de alcance, rentabilidad o configuración del módulo principal.

## Novedad 18.0.1.0.2 — Selección por establecimientos y locales

- En el formulario de Usuarios y permisos se agrega **Establecimientos** (selección múltiple) antes de **Locales autorizados**. Solo muestra establecimientos de la compañía del perfil.
- Seleccionar establecimientos completa sus locales vinculados. Seleccionar locales refleja los establecimientos ya creados. Elegir un local de un establecimiento no autoriza automáticamente sus otras tiendas.
- Los locales que no pertenezcan a ningún establecimiento se pueden seleccionar, combinar con los anteriores y guardar sin restricciones adicionales.
- Al actualizar el complemento, los perfiles antiguos reciben automáticamente las referencias informativas de establecimientos de sus locales, sin alterar sus asignaciones.
- El acceso efectivo del gerente continúa basado exclusivamente en `local_ids`; el nuevo campo no amplía permisos ni modifica el dashboard.
