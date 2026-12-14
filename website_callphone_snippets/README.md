# Callphone — Odoo 18 (18.0.8.0.0)

Actualización del mismo módulo `website_callphone_snippets`. Depende únicamente de `website`. Conserva los 12 snippets, incluidos Android/iOS y facturación electrónica; no incluye Mi centro de control.

## Plantillas nativas

1. Sustituir la carpeta, reiniciar Odoo y actualizar el módulo (no solo la lista de aplicaciones).
2. Seleccionar el sitio web Callphone. Entrar a Editar, hacer clic en el encabezado, abrir Estilo > Plantilla y seleccionar **Callphone - Modo nocturno**.
3. Hacer clic en el pie de página, Estilo > Plantilla, seleccionar **Callphone - Pie de página**. Guardar.
4. Salir del editor y pulsar la luna/sol. El cambio se recuerda por sitio web y navegador.

Las plantillas se registran por separado en `website.snippet_options`, con prioridad 90, tras los botones del selector nativo, siguiendo el patrón de Theme Prime. Conservan los XML IDs de las vistas de cabecera y pie anteriores. El registro de opciones anterior se reutiliza para el header; una vista independiente incorpora el footer. La migración actualiza solamente posibles copias por sitio de estas dos vistas de opciones. No activa plantillas automáticamente ni toca el contenido de páginas existentes.

Si no aparecen: comprobar que el módulo instalado sea `website_callphone_snippets` versión 18.0.8.0.0; que las dos vistas de opciones estén activas en Ajustes técnicos > Vistas; que el usuario sea diseñador del sitio web y la cabecera/pie estén visibles. Cerrar el editor y recargar. Si se activó el layout alternativo de `website_callphone_callphone` en Ajustes, desactivar sus opciones de cabecera/pie para que no interfiera. No desinstalar módulos que aporten recursos a páginas existentes. No es necesario reaplicar Theme Prime.

Los enlaces personalizados Callphone siguen siendo internos; no se añade ningún acceso personalizado a Odoo ni a rutas externas. Los enlaces antiguos de los bloques Callphone guardados se ocultan al visualizar la página. Si ya se insertó el bloque Herramientas y ayuda, puede editarse el texto anterior desde el constructor. Se elimina la campana y su lógica. La cabecera conserva el menú y el logo configurados en Odoo, los controles nativos opcionales (búsqueda, idioma, sesión, texto, redes y llamada a la acción) y el menú móvil nativo. El selector nocturno es el único botón añadido. Los enlaces nativos conservan su funcionamiento y deben desactivarse desde el editor si se desea una página estrictamente informativa. El HTML autónomo no simula funciones nativas que requieren Odoo. El modo nocturno cubre los bloques Callphone y fondos neutros habituales; los colores fijos de otros snippets/temas pueden requerir ajustes. Funciona fuera del editor. No modifica el backend.

La vista HTML es una previsualización autónoma, no una página que se importe en Odoo. No se ha probado la instalación real en Odoo.

La migración 18.0.8.0.0 renueva las copias del encabezado antiguo de Callphone que todavía contienen la campana, manteniendo su estado de activación. Si había personalizaciones directas en esa vista, vuelve a configurarlas desde el editor nativo. No se modifican menús ni páginas.
