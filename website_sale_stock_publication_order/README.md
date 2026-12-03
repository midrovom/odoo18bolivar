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

## 18.0.1.1.0 — Autocompletado de productos

El buscador nativo (`/website/snippet/autocomplete`, tipos `products` y
`products_only`) conserva los dominios, permisos, coincidencias y búsqueda
aproximada de Odoo. Obtiene todas las coincidencias de productos, calcula
stock libre agrupado (cantidad menos reservas) en el almacén del sitio y
empresa del sitio, y ordena por publicación y stock descendente antes de
aplicar el límite del buscador. Si no hay almacén configurado, usa el dominio
nativo de ubicaciones de almacenes de la empresa. Los empates mantienen el
orden original. Las sugerencias de categorías se conservan tras los productos
coincidentes, si quedan espacios. La búsqueda global `all` no cambia.

El catálogo sigue usando el controlador original y su configuración de orden.
No se modifica el HTML, ni se añaden assets, campos, cron o cambios de stock.
No se excluye XAD por código: se usa el ámbito de inventario del sitio.

Actualizar el módulo existente tras reiniciar Odoo; no desinstalarlo.
Validar con un usuario público e interno, productos con/sin stock, reservas,
variantes y más de cinco coincidencias. No se ha probado en un servidor Odoo
real. Una búsqueda muy amplia puede requerir más trabajo que la nativa.

## 18.0.1.2.0 — Compatibilidad con Theme Prime

Esta versión está destinada a instalaciones que ya tienen Theme Prime 18.
Se declara `theme_prime` como dependencia para asegurar el orden de carga
(incluye `droggol_theme_common` por dependencia transitiva).

Theme Prime usa `/website/dr_search` y llama a `autocomplete` con
`products_only`. Se conserva su búsqueda avanzada, aproximada, filtros,
sugerencias de categorías y marcas, fallback por `dr_search_domain`, diseño
y límite configurado (3–8). El buscador nativo conserva su límite propio.

El ranking se mueve de `product.template._search_fetch` a
`website._search_exact`, invocando la cadena de herencia original sin límite
solo para productos, y ordenando antes del recorte y renderizado. Se activa
únicamente durante búsquedas limitadas de productos en `_search_with_fuzzy`.
No se cambian las rutas, los assets ni el código del tema. El controlador
de tienda de la versión anterior se conserva sin cambios.

Se calcula stock libre de variantes activas, en ubicaciones internas de la
empresa y almacén del sitio; sin almacén explícito se usa el dominio de
almacenes de la empresa. No excluye XAD por código. Si aún existen quants
positivos en XAD dentro del ámbito consultado, podrían contar.

Reiniciar Odoo y actualizar `website_sale_stock_publication_order`.
En modo debug, el logger del módulo muestra cantidad de coincidencias y
resultados recortados. Verificar con un visitante y usuario interno,
con búsqueda avanzada activada/desactivada, y con más coincidencias que
el límite. No se ha ejecutado en una instancia Odoo ni se dispone del
código fuente de `droggol_theme_common` para verificar sus posibles overrides.
