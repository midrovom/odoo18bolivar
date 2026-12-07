# Prioridades de Bodegas — Odoo 18.0.2.0.0

Migración del addon website_warehouse_priority 16.0.2.0.0.
Conserva el nombre técnico, modelo, menú y IDs de vistas principales.
El flujo continúa siendo:
- Configurar las bodegas por sitio web.
- Una bodega por nivel P1, P2, P3; varias sin prioridad.
- Ocultar productos sin stock libre en las bodegas configuradas.
- Sumar stock físico menos reservas de la ubicación principal (lot_stock_id),
  igual que en la versión 16; no suma sububicaciones.
- Usar P1, P2, P3 y finalmente las bodegas sin prioridad (mayor stock primero).
- Validar carrito, checkout, pago y confirmación.
- Dividir líneas de pedido cuando se requieren varias bodegas y generar los
  movimientos usando la ruta de entrega de la bodega asignada.

## Compatibilidad con la API actual
Dependencias: website_sale_stock y stock_inventory_web_sync (versión
18.0.1.17.2 revisada). El módulo de rendimiento stock_inventory_web_sync_performance
18.0.1.1.0 puede mantenerse instalado. No se modifican los dos addons ni sus
cron, endpoints, ajustes, stock.quant, listas de precios o productos.
La dependencia explícita garantiza el orden de extensión de los métodos de
precios: hasta confirmar, se aplica la lógica original del sincronizador.
Al repartir se preservan precio, descuento e impuestos de la línea aceptada.
Se conserva la primera línea original y se crean únicamente los restantes
tramos. El almacén de cabecera se mantiene para no recalcular todo el pedido
por cada bodega; el campo de bodega de la línea controla el despacho.
Un recálculo explícito de precios vuelve a aplicar la lógica normal.

No instalar simultáneamente website_multi_warehouse_stock (el addon anterior
de selección simple), porque ambos modifican los hooks de stock web. Si ya
está instalado, desinstalarlo desde Aplicaciones antes de usar este addon y
configurar las bodegas nuevamente. No desinstalar los módulos de sincronización.

## Instalación
1. Descomprimir website_warehouse_priority en custom-addons de Odoo 18.
2. Reiniciar el servicio de Odoo 18 y actualizar la lista de aplicaciones.
3. Buscar e instalar Prioridades de Bodegas (quitar filtro Aplicaciones).
4. Sitio web > Configuración > Bodegas > Prioridad de Bodegas.
5. Agregar las bodegas de la compañía y elegir prioridades.
6. Las bodegas sin prioridad se ordenan por stock libre de cada producto.
Si un sitio no tiene configuración, se conserva el comportamiento estándar.

## Adaptaciones técnicas de Odoo 18
- list/form en vez de tree/form.
- is_storable en lugar de product.type == 'product'.
- sale_product_domain, _get_product_available_qty, _get_cart_and_free_qty y
  _verify_updated_quantity nativos; no se sustituye globalmente product._search.
- Se mantiene el endpoint JSON /shop/cart/validate_stock y el aviso de
  carrito nativo, con validación de productos publicados y compañía.
- Lecturas agrupadas por producto/bodega y consumo compartido de stock para
  impedir asignaciones duplicadas dentro del mismo pedido.
- Las rutas y reservas las procesa Odoo; no se escribe directamente
  stock.quant ni se crean ajustes manuales.
- Multi-compañía y almacenes archivados se excluyen.
- Click & Collect, si está instalado, mantiene su flujo de recogida nativo.

## Consideraciones de implantación
- El stock externo puede cambiar entre el carrito y la confirmación; comprobar
  también las políticas de reserva del almacén. Se recomienda reserva al confirmar.
- Los pedidos con combos que necesiten repartir una misma línea no se procesan
  automáticamente (no existían en el original v16); se informa antes del pago.
- Usar rutas normales de entrega de Odoo; probar cualquier ruta especial/MTO,
  kits, transportista, recompensas y temas personalizados antes de producción.
- Si dividir líneas cambia el total por redondeo de impuestos, se rechaza la
  confirmación para no cambiar indebidamente el importe aceptado. En ese caso
  se requiere revisión manual; probar en especial precios con varios decimales.
- La API original puede omitir ajustes de bodegas con reservas activas; este
  módulo no cambia esa regla.
- Se incluyen pruebas Odoo para prioridad, catálogo, cantidades repetidas y
  confirmación con movimientos. No se ha ejecutado una instancia Odoo real aquí.

En una base de pruebas con las dependencias instaladas:
./odoo-bin -c /ruta/odoo.conf -d BASE_PRUEBAS -i website_warehouse_priority --test-enable --test-tags /website_warehouse_priority --stop-after-init
