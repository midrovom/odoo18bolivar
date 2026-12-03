# Website - Prioridad de productos publicados por stock

Odoo 18 · 18.0.1.4.0. Actualización del módulo existente
`website_sale_stock_publication_order` (depende únicamente de
`website_sale_stock_order`, que depende de `website_sale_stock` nativo).
Sin dependencias de temas, sin assets, sin vistas ni cambios de configuración.

## Actualizar
1. Desinstalar únicamente la extensión anterior de búsqueda `theme_prime_stock_publication_search` (y `theme_stock_publication_search` si sigue instalada). No desinstalar ni cambiar el tema visual activo.
2. Reemplazar completamente la carpeta `website_sale_stock_publication_order`. Conservar `website_sale_stock_order`.
3. Reiniciar Odoo y actualizar `website_sale_stock_publication_order` desde Aplicaciones (quitar filtro Aplicaciones si es necesario).
4. Probar `/shop?search=Samsung` y el autocompletado nativo del buscador.

## Alcance
- Con búsqueda de texto en `/shop`, se ordenan todas las coincidencias antes del pager, incluso si el parámetro order es name asc, price asc o stock_asc. La búsqueda siempre prioriza publicación y stock descendente; el orden seleccionado no prevalece mientras haya texto.
- En el autocompletado de productos (tipos nativos `products` y `products_only`), se amplía únicamente la consulta de productos y se aplica el límite después de ordenar. No se altera el proveedor de categorías ni la búsqueda global mixta `all`.
- La navegación sin búsqueda conserva el funcionamiento del módulo anterior.
- Primero publicados, por free_qty descendente; después no publicados por free_qty descendente, solo si los permisos nativos ya los dejan ver. Empates conservan el orden de origen. No se cambia el dominio de coincidencias ni se eleva el permiso del recordset retornado.
- free_qty nativo por variante activa almacenable, acumulado por plantilla. Usa el almacén configurado en Website y su empresa; sin almacén, el alcance nativo de la empresa. No excluye XAD automáticamente.
- No cambia cantidades, precios, publicación, configuración del sitio ni temas.

## Diagnóstico
Buscar en el log `NATIVE_STOCK_SEARCH v18.0.1.4.0`. Muestra origen shop/autocomplete/search, website, empresa, almacén, total de coincidencias y los primeros 10 IDs con stock y publicación. Si no aparece tras probar, comprobar actualización del módulo y ruta efectiva. Si aparece pero stock difiere de la etiqueta visual, revisar almacén, reservas y configuración de disponibilidad.

Validación estática y simulada; no probado en una instancia Odoo real. Probar en una base de pruebas antes de producción.
