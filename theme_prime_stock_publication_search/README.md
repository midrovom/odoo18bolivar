# Theme Prime - Buscador por publicación y stock

Odoo 18 — 18.0.1.4.0. Dependencia directa: theme_prime. El nombre técnico y la
categoría Theme/Hidden se mantienen para Ajustes > Theme Customizations.

## Actualizar
Reemplazar COMPLETAMENTE la carpeta theme_prime_stock_publication_search , reiniciar Odoo y actualizar el módulo.
No aplicar como tema visual ni reinstalar Theme Prime. No se modifican los
módulos webpage_theme_common, droggol_theme_common, theme_prime o el módulo de ordenamiento del catálogo.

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
Interviene en /website/dr_search y /website/snippet/autocomplete y también en
/shop, /shop/page/N y /shop/category/... (incluidos prefijos de idioma) cuando
existe texto de búsqueda. En /shop conserva el recordset completo (limit=None)
para que el controlador de Odoo aplique su paginación normalmente. Las visitas
al catálogo sin búsqueda conservan su orden anterior. No reemplaza controladores;
si otro controlador aplica un orden explícito posterior (p. ej. stock_asc), ese
orden puede prevalecer. El dominio de búsqueda y sus filtros no se alteran.

## Diagnóstico
Buscar PRIME_STOCK_SEARCH en el log de Odoo (nivel INFO). Cada consulta de
productos registra sitio, empresa, almacén, ruta, cantidad de coincidencias,
límite y el total devuelto y una muestra de hasta diez IDs con existencias libres y publicación.
No registra el texto introducido ni muestra cantidades en la respuesta pública.
Si no aparece el registro, comprobar versión instalada y ruta real en Network.
Si los valores de stock no coinciden con lo esperado, verificar el almacén del
sitio y las reservas. La extensión no modifica datos ni configuración.

Se verificó sintaxis e integridad del ZIP y se simularon llamadas al método de
búsqueda con recordsets de prueba. No se ejecutó en una instancia real de Odoo.
