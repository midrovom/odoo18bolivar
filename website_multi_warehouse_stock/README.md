# Sitio web - Stock multialmacén (Odoo 18)

## Objetivo
Configurar varias bodegas por sitio web y utilizar exclusivamente la suma de
sus existencias libres para la disponibilidad del producto, los límites del
carrito y la validación nativa previa al pago. No altera la sincronización.

## Dependencias
- Odoo 18 con website_sale_stock (depende de inventario y ventas).
- Compatible por diseño con stock_inventory_web_sync 18.0.1.17.2 y
  stock_inventory_web_sync_performance 18.0.1.1.0: ambos escriben las
  existencias en stock.quant de los almacenes nativos de Odoo.
- No depende del API Administrator ni modifica sus campos, precios, cron o logs.

## Instalación
1. Copiar la carpeta website_multi_warehouse_stock a custom-addons.
2. Reiniciar el servicio correspondiente a Odoo 18.
3. Activar modo desarrollador, actualizar la lista de aplicaciones, buscar
   "Sitio web - Stock multialmacén" quitando el filtro Aplicaciones e instalar.
4. Habilitar almacenes múltiples en Inventario > Configuración > Ajustes,
   si el campo de almacén no es visible.
5. Sitio web > Configuración > Ajustes. Seleccionar el sitio a configurar.
   En Tienda - Productos > Inventario, seleccionar "Almacenes para stock web".
   Guardar y repetir para cada sitio.

## Ejemplo
ABS = 15, ANT = 10, CBA = 20. Seleccionar ABS y ANT da 25 unidades libres,
menos posibles reservas. CBA queda excluido. Si se quita toda la selección,
se utiliza el comportamiento original de Odoo. Los almacenes archivados no
aportan stock y no se consultan existencias de otras compañías.

Para mostrar cantidades y bloquear compras sin stock, el producto debe ser
almacenable (Bienes + Seguimiento de inventario), tener habilitada la
visualización de existencias y deshabilitada la venta sin stock. El umbral
nativo de visualización sigue vigente: aumentarlo si desea mostrar cantidades
mayores. Los productos que permiten venta sin stock conservan esa opción.

## Despacho y precios: importante
La selección múltiple sirve para disponibilidad de stock, no sustituye el
campo nativo Almacén del pedido. El almacén original sigue definiendo
la logística, incluso si no tiene toda la cantidad consolidada.
Para despachar desde varias bodegas, configure reabastecimientos/transferencias
entre almacenes o procese los despachos en el sistema externo. Este módulo
no crea automáticamente transferencias ni divide pedidos ni elige otro
almacén de despacho. Si no hay abastecimiento, una entrega puede quedar
pendiente aunque la tienda haya aceptado la compra según el stock consolidado.
Si utiliza recogida en tienda (Click & Collect), la validación de la bodega de
recogida es independiente y se mantiene el comportamiento nativo.

El módulo API existente calcula precios en la línea de venta según el almacén
del pedido/línea y las bodegas relacionadas del administrador de API. La nueva
selección no cambia esas reglas. Mantener coherente el almacén de despacho
con la configuración de precios y validar el precio mostrado y el del carrito.

## Validación
El ZIP contiene pruebas de integración Odoo (etiquetadas post_install).
Ejecutarlas en una base de pruebas; no ejecutar en producción:
    ./odoo-bin -c /ruta/odoo.conf -d BASE_PRUEBAS -i website_multi_warehouse_stock --test-enable --test-tags /website_multi_warehouse_stock --stop-after-init

Validar en una copia de la base real las extensiones propias de stock,
ordenamiento web, checkout y entrega, antes de desplegar en producción.
