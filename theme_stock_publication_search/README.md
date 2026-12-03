# Theme - Buscador por publicación y stock (18.0.1.1.0)

Odoo 18. Dependencia directa única: theme_prime. No depende de webpage_theme_common
ni de website_sale_stock_order ni de website_sale_stock_publication_order.
En esta instalación se utiliza el inventario que ya está disponible en Odoo.
Si no existe la funcionalidad de inventario, se mantiene la búsqueda original.

## Alcance

- Extiende exclusivamente product.template._search_fetch en las solicitudes
  /website/dr_search y /website/snippet/autocomplete.
- Llama a super() para mantener los dominios, permisos y sugerencias de respaldo
  (dr_search_domain) de Theme Prime; obtiene todas las coincidencias de productos,
  las ordena por publicación y stock libre descendente y después aplica el límite.
- Mantiene sin cambios el orden y procesamiento de categorías, marcas, atributos,
  sugerencias, búsqueda difusa, reportes, precios, renderizado y plantillas.
- No incluye JS, CSS, XML, assets, controladores ni cambios de datos.
- No cambia /shop ni el módulo independiente de ordenamiento de catálogo.
- Usa el almacén y empresa del sitio, las variantes activas y stock libre
  (cantidad menos reservas); no excluye XAD expresamente.
- La lectura elevada de inventario se restringe a los productos encontrados y
  a la empresa del sitio. Los productos visibles no cambian de permisos.
- En empates conserva el orden de la consulta original.
- Una búsqueda muy amplia puede requerir más trabajo que una consulta limitada.

## Actualización

Reemplazar COMPLETAMENTE la carpeta theme_stock_publication_search (no mezclar
los archivos: se elimina models/website.py). Reiniciar Odoo y actualizar el
módulo. Si no aparece por su nombre técnico, usar terminal, con el servicio
normal detenido:

    ./odoo-bin -c /ruta/odoo.conf -d NOMBRE_BASE -u theme_stock_publication_search --stop-after-init

Si aún no está instalado usar -i en lugar de -u. No seleccionar «Usar este tema»
ni cambiar el tema activo. No es necesario actualizar Theme Prime ni webpage.

## Comprobación

Activar DEBUG para odoo.addons.theme_stock_publication_search.models.product_template
para ver «Theme stock search: ...». Probar con un visitante y un usuario interno,
con búsqueda avanzada activa/inactiva y una palabra con más coincidencias que el
límite. Confirmar que el almacén del sitio sea el correcto. El código fue probado
con dobles de prueba y validación de sintaxis; no se ejecutó una instancia Odoo.
