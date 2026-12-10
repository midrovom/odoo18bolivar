# Callphone 2.0 — Bloques visuales para Odoo 18

Versión 18.0.2.0.0. Actualización del addon website_callphone_snippets (mismo nombre técnico). Depende únicamente de website. No es un tema. No crea ni modifica páginas, menús, cabeceras, pies ni rutas.

## Cambios

- Portada con la imagen del ecosistema tecnológico y mención al licenciamiento Android/iOS.
- Nuevo snippet independiente Licenciamiento Android/iOS, con ilustración de celular y miniatura en la categoría Callphone.
- Se retiran los enlaces directos /web de los bloques. El acceso a Odoo se gestiona en el encabezado o pie que tenga configurado el sitio.
- Se conservan los once identificadores originales y todos sus recursos previos, más el nuevo bloque.

## Actualización

Sustituya la carpeta del addon, reinicie Odoo y actualice el módulo. Abra Editar > Bloques > Callphone. Los snippets ya insertados son copias almacenadas en las páginas de Odoo: para actualizar su contenido, sustituya la portada y los bloques antiguos con botones, o edítelos manualmente. Arrastre el nuevo bloque de licenciamiento donde prefiera y guarde. No se modifica automáticamente ninguna página existente.

Los estilos están limitados a cp-block. Los bloques están disponibles en todos los sitios. El dashboard sigue siendo ilustrativo, con datos ficticios. Este addon no implementa encabezado, pie, modo oscuro global, controladores ni permisos de ERP. No se debe instalar otro addon que registre la misma colección de snippets si se quiere evitar bloques duplicados. No desinstale addons de los que dependan páginas publicadas sin migrar antes sus recursos.

Validación estática de XML, manifiesto, imágenes y registros; pendiente prueba en una instancia activa de Odoo 18.
