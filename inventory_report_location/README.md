# Inventory Report Location — Odoo 18.0.1.0.0

Migrado desde `inventory_report_location` 16.0.1.0.0, conservando el ID técnico del módulo y sus referencias principales.

## Uso

1. Inventario > Informes > Existencias > **Inventario a fecha y ubicación**.
2. Seleccione fecha/hora, una o varias ubicaciones, si desea sus sububicaciones y categorías.
3. **Confirmar** abre el informe de existencias filtrado. **Imprimir PDF** genera el informe completo según esos filtros.
4. En el listado de existencias, seleccione productos y use **REPORTE PDF**.

## Permisos

El grupo `Ocultar valores de costo y total costo` oculta las dos columnas monetarias del PDF. La impresión está restringida a usuarios del grupo Inventario/Usuario; nunca se utiliza `sudo()` para leer datos del stock.

## Detalles de la migración

- Se utiliza el contexto estándar `to_date` de Odoo 18 para las cantidades históricas, y `location` + `strict` para filtrar ubicaciones.
- Las categorías se aplican al dominio mediante `categ_id child_of`.
- Se utiliza `stock.product_product_stock_tree` de Odoo 18.
- Se elimina del manifest el parche de OWL 16 (importaba un controlador inexistente).
- Se desactiva la antigua ruta HTTP pública `/product/pdf_report`, que devolvía una acción Odoo y permitía solicitudes anónimas.
- El costo corresponde al costo estándar **actual** del producto, como hacía el módulo original. Odoo no reconstruye automáticamente el costo histórico de una fecha pasada para este PDF. El valor de inventario es una estimación de cantidad histórica × costo estándar actual, no un informe de valoración contable histórica.

## Instalación

Descomprima la carpeta `inventory_report_location` en addons personalizados, actualice la lista de aplicaciones e instale/actualice el módulo. Si se reemplaza una versión anterior en la misma base, no cambie el nombre técnico.

## Validación

Sintaxis Python, estructura XML y estructura del paquete verificadas fuera de Odoo. La instalación y el PDF deben probarse con una base Odoo 18 y datos de stock reales.
