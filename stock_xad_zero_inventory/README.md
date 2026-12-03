# Inventario - Puesta a cero XAD (Odoo 18)

Versión 18.0.1.2.0. Depende solamente de `stock`.

Al instalar por primera vez, `post_init_hook(env)` localiza el único almacén con código exacto `XAD` en toda la base (incluidos archivados), identifica su empresa y ajusta sus ubicaciones internas, incluyendo sububicaciones. Excluye otros almacenes. No usa API, no consulta códigos de productos externos, no instala menús, asistentes ni cron. Usa `stock.quant.inventory_quantity_auto_apply = 0.0` con `inventory_mode=True` para ajustar existencias positivas y negativas según precisión de UoM. Los quants ya en cero no se ajustan.

Si no existe XAD, hay varios XAD, la jerarquía es inconsistente, hay reservas/conteos pendientes o la ubicación de contrapartida no es virtual de inventario, aborta sin ajustar. Verifica el resultado y no ejecuta commits manuales. No elimina almacenes, productos, proformas ni precios. Odoo puede generar movimientos y valoración contable, y su limpieza nativa puede eliminar quants en cero.

## Instalación
1. Hacer respaldo y probar en copia; suspender temporalmente sincronizaciones de stock y movimientos concurrentes mientras se instala.
2. Si la versión anterior de este módulo (asistente) ya está instalada, desinstalarla ANTES de sustituir su carpeta. Una actualización normal no ejecuta `post_init_hook`.
3. Sustituir la carpeta del módulo, reiniciar Odoo, actualizar lista de aplicaciones e instalar `Inventario - Puesta a cero XAD`. Si no aparece, quitar el filtro Apps.
4. Revisar el inventario de XAD y los logs del servidor. Desinstalar el módulo si se desea; no revierte los ajustes. Una reinstalación volverá a ejecutar el ajuste.

No modifica la integración API existente: mantener XAD únicamente para precios, nunca para inventario. La ejecución es única por instalación, no una protección permanente contra futuras cargas.
