# Theme Prime - Buscador por publicación y stock

Versión 18.0.1.2.0 para Odoo 18.

El nombre técnico theme_prime_stock_publication_search coincide con el dominio
`theme_prime_%` de Theme Customizations, definido por droggol_theme_common.
La categoría Theme/Hidden evita presentarlo como un tema visual independiente.
Dependencia directa única: theme_prime. Sin instalación automática.

## Instalación

Si el anterior theme_stock_publication_search está instalado, desinstalarlo
primero mediante la gestión técnica de módulos (no cambiar el tema activo).
El cambio de nombre técnico se considera una instalación nueva.
Copiar la nueva carpeta al addons_path, reiniciar Odoo, activar el modo
desarrollador y actualizar la lista de aplicaciones.
En Ajustes > Sitio web, elegir el sitio que utiliza Theme Prime y abrir
Theme Customizations. Instalar la extensión desde su ficha de módulo.
No seleccionar «Usar este tema» ni cambiar el tema activo.
No es necesario modificar Theme Prime, droggol_theme_common ni webpage_theme_common.
Si se necesita instalación técnica alternativa, usar -i theme_prime_stock_publication_search.

## Alcance

Se conserva exactamente el código Python de la versión anterior 18.0.1.1.0.
Solo modifica el orden de las coincidencias de productos en el autocompletado,
por publicación y stock libre descendente antes del límite, respetando el almacén
y empresa del sitio. No cambia /shop, marcas, categorías, animaciones, HTML,
CSS, JS, vistas ni precios. No excluye XAD explícitamente.
El registro DEBUG es odoo.addons.theme_prime_stock_publication_search.models.product_template.
No se ha ejecutado en una instancia real de Odoo; validar en una copia de la base.
