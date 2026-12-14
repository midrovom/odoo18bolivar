# Callphone — Odoo 18 (18.0.7.0.0)

Actualización del mismo módulo `website_callphone_snippets`. Depende únicamente de `website`. Conserva los 12 snippets, incluidos Android/iOS y facturación electrónica; no incluye Mi centro de control.

## Plantillas nativas

1. Sustituir la carpeta, reiniciar Odoo y actualizar el módulo (no solo la lista de aplicaciones).
2. Seleccionar el sitio web Callphone. Entrar a Editar, hacer clic en el encabezado, abrir Estilo > Plantilla y seleccionar **Callphone - Modo nocturno**.
3. Hacer clic en el pie de página, Estilo > Plantilla, seleccionar **Callphone - Pie de página**. Guardar.
4. Salir del editor y pulsar la luna/sol. El cambio se recuerda por sitio web y navegador.

Las plantillas se registran por separado en `website.snippet_options`, con prioridad 90, tras los botones del selector nativo, siguiendo el patrón de Theme Prime. Conservan los XML IDs de las vistas de cabecera y pie anteriores. El registro de opciones anterior se reutiliza para el header; una vista independiente incorpora el footer. La migración actualiza solamente posibles copias por sitio de estas dos vistas de opciones. No activa plantillas automáticamente ni toca el contenido de páginas existentes.

Si no aparecen: comprobar que el módulo instalado sea `website_callphone_snippets` versión 18.0.7.0.0; que las dos vistas de opciones estén activas en Ajustes técnicos > Vistas; que el usuario sea diseñador del sitio web y la cabecera/pie estén visibles. Cerrar el editor y recargar. Si se activó el layout alternativo de `website_callphone_callphone` en Ajustes, desactivar sus opciones de cabecera/pie para que no interfiera. No desinstalar módulos que aporten recursos a páginas existentes. No es necesario reaplicar Theme Prime.

La navegación Callphone solo enlaza a secciones de la misma página; se retiran todos los accesos a Odoo y rutas externas de las plantillas. Los enlaces antiguos de los bloques Callphone guardados se ocultan al visualizar la página. Si ya se insertó el bloque Herramientas y ayuda, puede editarse el texto anterior desde el constructor. La campana es informativa, sin conexión a notificaciones reales. El modo nocturno cubre los bloques Callphone y fondos neutros habituales; los colores fijos de otros snippets/temas pueden requerir ajustes. Funciona fuera del editor. No modifica el backend.

La vista HTML es una previsualización autónoma, no una página que se importe en Odoo. No se ha probado la instalación real en Odoo.
