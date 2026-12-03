# Website - Prioridad de productos publicados por stock

Extensión para Odoo 18 del módulo personalizado `website_sale_stock_order`.

## Instalación

1. Mantener instalado el módulo original `website_sale_stock_order`.
2. Copiar la carpeta `website_sale_stock_publication_order` a custom-addons.
3. Reiniciar Odoo y actualizar la lista de aplicaciones en modo desarrollador.
4. Buscar e instalar «Website - Prioridad de productos publicados por stock».
5. Seleccionar «Stock: mayor a menor» como orden de la tienda, si no está seleccionado.

## Comportamiento

Se llama primero al controlador original, que ordena por cantidad libre del
almacén del sitio web antes de paginar. A continuación, una ordenación estable
prioriza los productos publicados en el sitio actual. Dentro de cada grupo se
mantiene el orden descendente por stock, incluidos los valores cero y negativos.
No se realiza una segunda consulta de stock ni se modifican los datos de productos.
Se mantienen la búsqueda, filtros, categorías, paginación y permisos nativos.
Los productos no publicados solo aparecen si el dominio original y los permisos
permiten mostrarlos. No se incluyen productos nuevos en el conjunto de resultados.
Los demás criterios de ordenamiento, incluido stock ascendente, no se alteran.

No añade campos, vistas, permisos, cron ni cambios de configuración.
Al desinstalar esta extensión se conserva el módulo original y su ordenamiento.
