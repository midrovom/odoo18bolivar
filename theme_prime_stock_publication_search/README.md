# Theme Prime - Buscador por publicación y stock

Odoo 18 — 18.0.1.3.0. Dependencia directa: theme_prime. El nombre técnico y la
categoría Theme/Hidden se mantienen para Ajustes > Theme Customizations.

## Actualizar
Reemplazar COMPLETAMENTE la carpeta theme_prime_stock_publication_search (se
eliminó models/product_template.py), reiniciar Odoo y actualizar el módulo.
No aplicar como tema visual ni reinstalar Theme Prime. No se modifican los
módulos webpage_theme_common, droggol_theme_common, theme_prime o el catálogo.

## Qué cambia
La extensión de website._search_exact solicita todas las coincidencias de
product.template al método original, que conserva búsqueda por código/nombre,
permisos y dominios, incluidos los productos de respaldo de Theme Prime.
Después ordena por publicación y cantidad libre descendente, antes del límite.
El cálculo usa _compute_dr_free_qty_quantities_dict de droggol_theme_common,
que es el utilizado por su campo dr_free_qty y por el indicador de agotados.
Respeta el almacén del sitio y la empresa; sin almacén configurado, aplica
el alcance nativo de existencias de la empresa. No excluye XAD explícitamente.
No cambia el orden de categorías, marcas, ni sugerencias textuales. Tampoco
oculta productos agotados: completan los resultados cuando corresponda.
Solo interviene en /website/dr_search y /website/snippet/autocomplete, no /shop.

## Diagnóstico
Buscar PRIME_STOCK_SEARCH en el log de Odoo (nivel INFO). Cada consulta de
productos registra sitio, empresa, almacén, ruta, cantidad de coincidencias,
límite y los IDs, existencias libres y estado de publicación seleccionados.
No registra el texto introducido ni muestra cantidades en la respuesta pública.
Si no aparece el registro, comprobar versión instalada y ruta real en Network.
Si los valores de stock no coinciden con lo esperado, verificar el almacén del
sitio y las reservas. La extensión no modifica datos ni configuración.

Se verificó sintaxis e integridad del ZIP y se simularon llamadas al método de
búsqueda con recordsets de prueba. No se ejecutó en una instancia real de Odoo.
