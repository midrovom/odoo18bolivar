# Inventario - Puesta a cero XAD (Odoo 18)

Versión 18.0.1.4.0. Se ejecuta automáticamente al instalar por primera vez (post_init_hook). Sin menús, asistentes, cron, conexión API ni hook de desinstalación. Si la instalación anterior falló, reemplazar la carpeta, reiniciar e instalar. Si ya estaba instalado, desinstalar antes de instalar esta versión.

## Alcance y protección
- Único almacén con código exacto XAD en toda la base, su empresa y sus ubicaciones internas propias. Si no se puede identificar de forma segura, se detiene la instalación.
- Si cualquier quant de una variante (product.product) en XAD tiene reserved_quantity distinto de cero o inventory_quantity_set activo, se omiten todos los quants de esa variante en XAD, aunque otros quants de ella no tengan esas condiciones. Incluye conteos pendientes con valor cero. No se liberan reservas ni se descartan conteos pendientes. Las reservas o conteos de otras bodegas no son criterio de exclusión.
- Se ajustan a cero únicamente los quants elegibles de XAD con cantidad no nula según precisión de la unidad de medida, mediante inventory_quantity_auto_apply y el ajuste nativo de Odoo. No se escriben directamente quantity ni reserved_quantity. Contrapartida virtual de inventario; puede generar valoración contable.
- La comprobación final excluye los productos protegidos, que pueden conservar existencias. El registro del servidor (INFO) incluye el número de productos ajustados y omitidos, quants, reservas, conteos pendientes y referencias internas de productos omitidos.
- No se modifican precios, proformas, configuración de almacenes ni existencias de otras bodegas por escritura directa. No hay commits manuales. Un error en los ajustes elegibles revierte la operación.

## Uso
Respaldar la base, probar en copia y detener temporalmente sincronizaciones y operaciones de inventario concurrentes. Instalar, verificar las cantidades y consultar el log si se requiere identificar productos omitidos. Desinstalar no revierte los ajustes. Si se usa XAD como almacén en el futuro, se puede volver a actualizar con el proceso habitual.
