# Analytics Sales — Gerente de ventas (Odoo 18)

Complemento independiente del módulo **analytics_sales 18.0.1.1.94**.

## 18.0.1.0.33 — Ficha de producto en Inventario

Sustituye la carpeta `analytics_sales_gerente_ventas`, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones sin desinstalar. Recarga con **Ctrl + F5**. Si ya tienes seleccionada la opción **Inventario de Odoo (SKU)** y las fichas están activas, conserva la configuración. Abre **Análisis de stock → Productos** y selecciona el producto. No hace falta sincronizar los saldos otra vez.

El detalle consulta la referencia interna de la variante. Si no puede resolverla, busca una plantilla activa de la misma referencia con una sola variante. Se mantienen los permisos del usuario, la compañía y el control de bodegas autorizadas. Las coincidencias ambiguas se descartan.

La imagen, los atributos y la descripción comercial se leen por separado. Si falla una sección, se muestran las demás sobre los indicadores y el desglose por bodega. Si la ficha no se puede mostrar, el mensaje ayuda a identificar la causa. El registro del servidor identifica los errores de lectura con el texto `Ficha local` y la referencia consultada.

## Historial

## 18.0.1.0.32 — Fichas desde Inventario de Odoo

Esta versión conserva el origen **Tienda web** al actualizar. La selección se hace por compañía.

1. Sustituye la carpeta del complemento por la de este ZIP. Reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones sin desinstalar. El complemento declara la dependencia estándar `product`.
2. En **Analytics Sales → Administración → Configuración API → Fichas de producto**, marca **Activar fichas de producto**, selecciona **Inventario de Odoo (SKU)** en **Origen de la ficha** y guarda.
3. Vuelve a abrir **Análisis de stock**. En **Productos**, selecciona un código conocido y comprueba la foto, la descripción y las especificaciones. Prueba dos variantes del mismo producto y verifica que cada una muestre sus valores.

La ficha se lee al abrir el detalle. El código `producto` de `getstockmov` se compara con la referencia interna (`default_code`) de una variante activa de la compañía o compartida, sin distinguir mayúsculas. Se respetan el inventario autorizado y los permisos de lectura del usuario. Si no se encuentra una coincidencia única, el tablero conserva los saldos sin asociar una ficha equivocada.

- La imagen de la variante tiene prioridad sobre la de la plantilla. Se presenta una miniatura de hasta 640 píxeles y se conserva la ampliación del detalle.
- Se muestran los valores de la variante y los atributos comunes de la plantilla. La descripción usa el primer texto disponible entre `description_ecommerce`, `website_description` y `description_sale`. Los bloques exclusivos del tema o campos personalizados pueden requerir una adaptación. No se leen notas internas.
- En este modo la ficha no se descarga de la página, no se guarda una segunda copia y la carga web por lotes omite la compañía. Al cerrar y abrir la ficha se consulta otra vez Odoo. Las fichas web guardadas se conservan si se vuelve a seleccionar **Tienda web**. No hay cambios automáticos de origen.
- `getstockmov` mantiene los datos de existencias, entradas, movimientos, fechas y ventas en USD. El resto del tablero, permisos y exportaciones conserva el comportamiento de la versión 18.0.1.0.31.

## 18.0.1.0.31 — Fichas web de todo el inventario

### Puesta en marcha en Odoo 18

1. Reemplaza la carpeta `analytics_sales_gerente_ventas` por la del ZIP, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones sin desinstalar. Recarga el navegador con **Ctrl + F5**.
2. Abre **Analytics Sales → Administración → Configuración API → Fichas web de todo el inventario** con el perfil Administrador de la compañía.
3. Marca **Activar fichas de todo el inventario**, confirma que la URL es `https://advance.com.ec/` y guarda. Si ya tenías las fichas activas en la versión 18.0.1.0.30, se conserva la activación y se inicia la preparación automática. El código de prueba anterior no limita la carga.
4. La tarea **Analytics Sales | Fichas web de todo el inventario** se ejecuta cada minuto. El botón **Programar fichas pendientes** también solicita una ejecución al planificador de Odoo. No necesitas introducir códigos ni dejar la pantalla abierta. Recarga el formulario para consultar el avance.

### Alcance y rendimiento

- La fuente es la última consulta de `getstockmov` guardada para cada compañía. Incluye los productos sin existencias. Cada código se procesa una vez por compañía, aunque aparezca en varias bodegas. Las búsquedas y filtros del usuario no recortan la cola y cada perfil sigue viendo únicamente los productos autorizados.
- Cada ejecución toma hasta cinco referencias en total, una por una, y deja de iniciar nuevas consultas después de 18 segundos. Si hay varias compañías activas, se reparte el turno. Con 3.745 códigos y cinco por minuto, la primera carga requiere aproximadamente 12 horas y media en condiciones ideales. Los tiempos reales dependen de la web y del planificador.
- El cron de inventario y el botón de actualización de saldos no descargan fotos. Una vez sincronizado el stock, los códigos nuevos quedan disponibles para el siguiente lote. Si alguien abre un producto pendiente, se adelanta su consulta. Las dos rutas usan la misma ficha y el mismo bloqueo.
- Cada consulta inicial puede hacer varias peticiones, una para buscar la referencia, otra para leer la ficha y otra para la foto. Se almacena una copia local por producto y compañía, con una imagen JPEG de hasta 640 píxeles de lado. El tablero inicial no recibe todas las imágenes. La foto se envía al abrir el detalle.
- El contador separa las fichas guardadas, las referencias nuevas y las que esperan reintento. Los códigos sin coincidencia única en la tienda se revisan a los siete días. Un fallo de conexión o de descarga de foto permite reintentar a partir de dos horas. El código sigue visible en el inventario aunque falten datos web.
- En **Opciones avanzadas y mantenimiento**, puedes renovar una ficha si cambió en la tienda. Para Advance deja vacía la URL alternativa. Cambiar la fuente deja las fichas pendientes para la nueva URL. Desactivar las fichas detiene la carga y conserva lo almacenado.

### Historial de versiones

Las secciones siguientes describen el funcionamiento de versiones anteriores. Desde la 18.0.1.0.31 la carga de fichas se realiza automáticamente para todo el inventario activo en la API.

## 18.0.1.0.30 — Ficha de producto de Advance

### Actualización y puesta en marcha

1. Sustituye la carpeta `analytics_sales_gerente_ventas` por la del ZIP. Reinicia el servicio de Odoo 18, actualiza el complemento en Aplicaciones y recarga con **Ctrl + F5**. Conserva el módulo principal y las API de inventario.
2. Con el perfil Administrador, abre **Analytics Sales → Administración → Configuración API → Ficha web del producto**. La configuración es independiente para cada compañía.
3. Verifica que **URL de la tienda** sea `https://advance.com.ec/`. Deja **URL de imagen alternativa** en blanco. Para hacer una prueba, escribe una referencia publicada de la compañía, por ejemplo `008003002XIA25128RN17LNEG`, en **Código para probar o actualizar** y pulsa **Probar y actualizar esta ficha**. El aviso confirma si se obtuvo una imagen, una descripción y cuántos atributos se guardaron. Esta prueba guarda la ficha del código indicado.
4. Marca **Mostrar ficha web en inventario** y guarda el formulario. Esta opción empieza desactivada para que cada administrador decida cuándo habilitar la consulta en su compañía.
5. Vuelve a abrir **Análisis de stock → Productos → Detalle de inventario**. Pulsa una fila. Puedes ampliar la imagen y desplegar **Ficha técnica** si hay más de tres atributos. El stock y las ventas se siguen obteniendo de `getstockmov`.

### Consultas y rendimiento

- Al abrir un producto, el servidor verifica el perfil, la compañía y la presencia del código en una bodega autorizada. No se envían existencias, importes de ventas ni datos de proveedores a la web.
- La primera consulta busca el código en `/shop?search={codigo}`, identifica un único enlace compatible, lee la página de detalle y descarga la foto principal. Si hay una referencia visible en el nombre del archivo de la imagen se contrasta con la solicitada. Los productos sin publicar, las coincidencias ambiguas y las fichas con códigos discordantes pueden quedar sin datos web.
- Se guarda una sola copia por compañía y código de producto, compartida por todas las bodegas. Se almacena la descripción como texto, hasta 32 atributos y una imagen JPEG de hasta 640 píxeles de lado. La tabla de la ficha se mantiene separada de los saldos. Ni el cron ni **Actualizar información** descargan el catálogo. Ninguna imagen se incluye en la descarga inicial del tablero.
- Una ficha guardada se reutiliza aunque el stock cambie o el código desaparezca temporalmente. Para renovarla usa **Probar y actualizar esta ficha** y vuelve a abrir el análisis. Un cambio en la fuente se aplica a cada producto la siguiente vez que se consulte. Desactivar la opción conserva los datos para cuando vuelva a habilitarse.
- Ante fallos de conexión, ausencia de coincidencia o fallos de descarga de la imagen, la siguiente consulta automática se permite pasadas dos horas y solo cuando alguien vuelva a abrir esa referencia. La prueba manual permite reintentar antes. Si la página carece de algún campo, se muestran los disponibles. Las fichas válidas se conservan si la actualización manual falla.
- La web debe ser pública y accesible desde el servidor Odoo. El módulo identifica el catálogo y las secciones de producto de Advance. Si cambia la estructura del sitio, conviene probar primero una referencia conocida. La alternativa avanzada es una URL de ficha HTML o JSON con `{codigo}` en la ruta o parámetros. Para fuentes con otra ruta de imagen se admite una plantilla de imagen con el mismo marcador. No introduzcas credenciales en las direcciones.

## 18.0.1.0.29 — Selectores del tablero

Los selectores de inventario utilizan el fondo de los paneles, texto blanco y una altura mínima de 44 px. Los controles de ventas conservan el color de los demás campos comerciales. Se mantiene el formato de ventas en USD.

Al abrir el análisis se incluyen todas las bodegas autorizadas. Los botones de selección rápida se calculan con el inventario recibido para el perfil. Permiten aislar o excluir las dos bodegas con mayor stock y excluir las que incluyen las palabras robo, hurto o incidencia en su nombre. Los cambios se confirman con **Aplicar filtros**.

Para actualizar desde la versión 18.0.1.0.27 o 18.0.1.0.28, sustituye la carpeta del complemento, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas**. Recarga el navegador con **Ctrl + F5**. Se conservan los importes sincronizados.

## 18.0.1.0.28 — Ventas en dólares

El campo **Ventas** de `getstockmov` contiene importes en dólares estadounidenses. El resumen, los gráficos, las tablas, la ficha de producto y la impresión muestran **Ventas (USD)** con dos decimales. El CSV conserva el importe numérico con punto decimal y dos decimales. Un dato ausente permanece vacío en el archivo y se muestra como una raya en pantalla.

Para actualizar desde la 18.0.1.0.27, reemplaza la carpeta `analytics_sales_gerente_ventas`, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones. Recarga la página con **Ctrl + F5**. Se conserva el campo técnico `sales_qty` y se reutilizan los importes sincronizados, sin conversión de moneda ni una nueva consulta al ERP.

## 18.0.1.0.27 — Selectores, proveedor y gráficos paginados

### Actualización

1. Conserva el módulo base **analytics_sales 18.0.1.1.94** y reemplaza la carpeta `analytics_sales_gerente_ventas` por la del ZIP.
2. Reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones sin desinstalarlo.
3. Recarga las pestañas abiertas con **Ctrl + F5** para cargar los estilos y las restricciones de esta versión.

Al actualizar desde la versión 18.0.1.0.26 se mantienen las asignaciones de locales, las conexiones a las API, las tareas programadas y los datos sincronizados. No se necesita una nueva descarga de inventario para ver estos cambios.

### Cambios en la consulta

- Los selectores de los paneles de Analytics Sales tienen fondo negro y texto blanco, incluidas las opciones de línea, marca y proveedor. Los estilos se limitan a estos paneles.
- En **Análisis de stock**, el perfil **Supervisor** no recibe el proveedor desde el servidor. Se omite en los filtros, la búsqueda, la agrupación, la ficha del producto y las dos exportaciones CSV. El CSV del supervisor tiene 12 columnas. Administrador, Gerente de ventas y Tienda conservan las 13 columnas y el acceso previo al proveedor dentro de sus bodegas autorizadas.
- En **Bodegas → Comparación de bodegas** y **Productos → Concentración por línea**, el gráfico presenta hasta 15 resultados por página, ordenados de mayor a menor. **Anterior** y **Siguiente** permiten consultar el resto de la selección. La tabla inferior tiene su propia paginación. Al cambiar el indicador o la agrupación, el gráfico vuelve a la primera página.
- También aparecen las categorías cuyo valor sea cero o esté sin informar. Una raya identifica la ausencia del dato. La escala utiliza el máximo de todos los resultados filtrados. Cuando el máximo de una página es positivo y menor que el general, **Ampliar barras** permite comparar mejor las cantidades pequeñas. Los porcentajes se calculan siempre sobre el total filtrado. **Restaurar escala** o cambiar de página recupera la escala general.

---


## 18.0.1.0.26 — Análisis de stock con el diseño del informe gerencial

### Cómo actualizar

1. Conserva el módulo principal **analytics_sales 18.0.1.1.94**. Reemplaza la carpeta `analytics_sales_gerente_ventas` por la del ZIP y reinicia el servicio de Odoo.
2. En Aplicaciones, actualiza **Analytics Sales - Gerente de Ventas** sin desinstalarlo. Recarga el navegador con **Ctrl + F5**.
3. Abre **Analytics Sales → Análisis de stock**. Si vienes de la versión 18.0.1.0.24 o anterior y faltan ventas, usa **Actualizar información** con un perfil de Administrador o Gerente de ventas.

La actualización desde la 18.0.1.0.25 cambia la presentación del análisis de stock. Mantiene los modelos, los permisos, las asignaciones de locales, la configuración de las APIs y las tareas programadas. Los datos y los indicadores se obtienen de Odoo. El complemento funciona sin el HTML independiente.

### Secciones

- **Resumen** presenta el stock neto, los productos únicos, las entradas, los movimientos y las ventas. El anillo muestra los días desde el último movimiento. Pulsa una franja para consultar los productos de ese rango. Las barras por línea permiten alternar entre movimientos y ventas.
- **Bodegas** compara el inventario y la actividad por ubicación. Pulsa una bodega para ver los productos que corresponden a esa selección.
- **Productos** permite comparar líneas, marcas, proveedores y productos. La tabla se puede ordenar, consolidar por código o desglosar por bodega. Pulsa una fila para consultar las existencias y las ventas del producto en sus bodegas.
- **Sin movimientos** muestra el stock positivo con frecuencia cero. Si el mismo producto registra actividad en otras bodegas seleccionadas, el diagrama permite explorar esos casos antes de evaluar traslados.

### Uso y alcance

**Filtros** permite buscar productos y elegir varias bodegas, una línea, una marca y un proveedor. Los filtros rápidos se generan a partir de las bodegas autorizadas. Los rangos de días de la tabla de productos afectan únicamente a esa tabla.

**Exportar CSV** descarga los 13 campos de todas las filas que cumplen los filtros generales. **CSV de esta tabla** incluye las filas de todas las páginas del detalle seleccionado. El icono de impresión prepara un resumen en fondo claro para papel o PDF.

Los cuatro perfiles conservan el acceso de la versión 18.0.1.0.25. Cada perfil ve y exporta únicamente las bodegas que le permite el servidor. **Actualizar información** está disponible para Administrador y Gerente de ventas. **Recargar vista** muestra los últimos datos disponibles en Odoo para Supervisor y Tienda.

La hora de actualización se muestra en la zona horaria del navegador. La fecha y los días desde el último movimiento provienen de `getstockmov`. Las prioridades orientan la revisión y no ejecutan transferencias ni ajustes de stock.

---

## Historial de versiones anteriores

Las secciones siguientes describen cada versión en la fecha de su publicación.

## 18.0.1.0.25 — Ventas y movimientos por línea

### Actualización desde la versión 18.0.1.0.24

1. Conserva el módulo principal **analytics_sales 18.0.1.1.94**. Sustituye la carpeta `analytics_sales_gerente_ventas` por la del ZIP y reinicia Odoo.
2. En Aplicaciones, actualiza **Analytics Sales - Gerente de Ventas** sin desinstalarlo. Recarga el navegador con **Ctrl + F5**.
3. En **Analytics Sales → Análisis de stock**, pulsa **Actualizar información** con el perfil Administrador o Gerente de ventas. Este paso obtiene el campo `Ventas` de `getstockmov` que la versión anterior descartaba. También se puede esperar a la próxima sincronización programada.

### Lectura del tablero

- **Análisis de inventario por producto** muestra la columna ordenable **Ventas** junto a Ingresos y Frecuencia. El consolidado suma los importes en USD por código en las bodegas filtradas. El detalle y el desglose muestran las ventas de cada bodega.
- **Movimientos por línea de producto** agrupa por `nLinea`. La opción **Movimientos** suma `Frecuencia` y la opción **Ventas** suma los importes en USD. El porcentaje expresa la participación de la línea sobre el total filtrado. La barra más larga corresponde al mayor valor. Pulsa una barra para consultar sus productos.
- Los totales y el gráfico consideran toda la selección, incluidas las filas fuera de la primera página. El CSV conserva las 12 columnas originales y agrega `Ventas` como columna 13.
- El reporte utiliza la última respuesta del ERP. Si falta `Ventas`, el tablero lo advierte y el CSV deja la celda en blanco. Un cero recibido se registra como cero. El ERP entrega las ventas en dólares.

### Perfiles de Análisis de stock

| Perfil | Bodegas visibles | Acción desde la vista de stock |
| --- | --- | --- |
| Administrador | Todas las de la compañía activa | Actualizar información |
| Gerente de ventas | Las autorizadas por sus locales | Actualizar información |
| Supervisor | Las autorizadas por sus locales | Recargar vista |
| Tienda | Las autorizadas por su local | Recargar vista |

El servidor limita los datos antes de enviarlos al navegador. Compara el nombre de la bodega (`nBodega`) con el nombre del local autorizado y admite las bodegas de un establecimiento cuando el perfil tiene asignados todos sus locales. Los filtros, los indicadores y el CSV respetan ese alcance. **Recargar vista** consulta los datos ya sincronizados en Odoo. Se conservan los permisos de configuración, costos y rentabilidad.

---

## 18.0.1.0.24 — Análisis de inventario por producto

Para actualizar desde la 18.0.1.0.23, sustituye la carpeta `analytics_sales_gerente_ventas`, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones. Recarga el navegador. Se conservan la configuración de `getstockmov`, las asignaciones de locales y los datos sincronizados.

1. **Análisis de inventario por producto** reúne las dos vistas del inventario en una sola tabla.
   - **Consolidado por producto** abre con una fila por código, ordenada por stock de mayor a menor. Suma las existencias, los ingresos informados y la frecuencia de las bodegas seleccionadas. La fecha y los días son los del movimiento más reciente.
   - **Detalle por bodega** muestra una fila por combinación de producto y bodega. Empieza ordenado por frecuencia de mayor a menor.
   - Pulsa una fila para ver la distribución. El **% de distribución del stock** es el stock de la bodega dividido por el total del mismo producto en las bodegas filtradas y multiplicado por 100. Si el total no es positivo o la existencia de esa bodega es negativa, se muestra una raya.
2. **Movimiento por Bodega** conserva los porcentajes de participación en el stock y los movimientos filtrados. Pulsar el nombre de una bodega filtra el tablero.
3. **Productos con stock y sin movimientos** muestra los registros con stock positivo y frecuencia cero, y permite identificar los productos con actividad en otras bodegas de la selección.

Cambiar la vista conserva los filtros y el orden de cada modalidad. Las tablas muestran grupos de 50 filas. Los indicadores se calculan sobre toda la selección. El CSV mantiene las 12 columnas y todas las filas por producto y bodega. En el consolidado agrupa las filas por producto en el orden elegido.

La pestaña de stock sigue disponible para el administrador de la compañía activa y para el gerente en sus bodegas autorizadas. Se utiliza la última sincronización del ERP. Los ingresos y las fechas que no fueron informados quedan en blanco en el CSV. Una fecha en ámbar indica más de 365 días según el ERP.

## Acceso y alcance

- Agrega el rol **Gerente de ventas** en Analytics Sales → Administración → Usuarios y permisos.
- Solo un Administrador de Analytics Sales puede crear o editar perfiles y asignar locales `nlocal`.
- El gerente ve **solo los locales que tiene asignados** dentro de la compañía activa; las consultas de ventas y costos se verifican desde el backend.
- Muestra los indicadores de venta, costos, utilidad, margen, rentabilidad por marca y comparativo de locales autorizados.
- Mantiene el gráfico Tipoventa y considera DC como documento de venta FA según el módulo principal.
- No se le concede el grupo Administrador, ni permisos de escritura sobre configuraciones, metas o APIs.
- No aparecen menús de Administración ni importación manual; el botón **Actualizar información** está disponible a todos los perfiles y vuelve a consultar solo sus locales. No se le entregan datos globales de bodegas.

## Instalación

1. Conservar instalada la versión **analytics_sales 18.0.1.1.94**.
2. Colocar esta carpeta como otro addon (junto al módulo principal) en `addons_path`.
3. Reiniciar Odoo, actualizar la lista de aplicaciones e instalar **Analytics Sales - Gerente de Ventas**.
4. Con un administrador de Analytics Sales, abrir **Administración → Usuarios y permisos**.
5. Crear o editar el perfil para la compañía seleccionada, elegir **Gerente de ventas** y agregar uno o más locales.
6. Abrir sesión con ese usuario y consultar **Panel comercial**.

El grupo técnico `Analytics Sales / Gerente de ventas` se asigna automáticamente desde el perfil.
No asignar adicionalmente `Analytics Sales / Administrador` al mismo usuario.

## Validación

Incluye tests de Odoo que comprueban el alcance por local, costos/rentabilidad y prohibición de accesos de administración.
La prueba funcional debe realizarse en una instancia real de Odoo 18.


## Corrección 18.0.1.0.1

- Compatible con herencia de vistas en Odoo 18: la extensión del formulario de Usuarios y permisos se ancla al campo técnico `local_ids` en lugar del atributo traducible `string`.
- Sin modificaciones a las reglas de alcance, rentabilidad o configuración del módulo principal.

## Novedad 18.0.1.0.2 — Selección por establecimientos y locales

- En el formulario de Usuarios y permisos se agrega **Establecimientos** (selección múltiple) antes de **Locales autorizados**. Solo muestra establecimientos de la compañía del perfil.
- Seleccionar establecimientos completa sus locales vinculados. Seleccionar locales refleja los establecimientos ya creados. Elegir un local de un establecimiento no autoriza automáticamente sus otras tiendas.
- Los locales que no pertenezcan a ningún establecimiento se pueden seleccionar, combinar con los anteriores y guardar sin restricciones adicionales.
- Al actualizar el complemento, los perfiles antiguos reciben automáticamente las referencias informativas de establecimientos de sus locales, sin alterar sus asignaciones.
- El acceso efectivo del gerente continúa basado exclusivamente en `local_ids`; el nuevo campo no amplía permisos ni modifica el dashboard.

## Novedad 18.0.1.0.3 — Actualizar información para todos los perfiles

- Muestra **Actualizar información** a Tienda, Supervisor, Gerente de ventas y Administrador.
- La acción manual utiliza las tres APIs ya configuradas (anuales, mensuales y bodegas), igual que el botón original, para la compañía activa.
- Solo se permite a usuarios internos con perfil Analytics Sales válido y locales autorizados según su rol. La validación se hace **antes** de ejecutar la importación con privilegios técnicos.
- La respuesta a los perfiles distintos del administrador no incluye totales globales, IDs de APIs ni sus errores internos. Después de actualizar se recarga su dashboard con el mismo alcance y filtros.
- No habilita Configuración API, Importar Excel, sincronizaciones individuales, metas ni administración de usuarios. No altera los cron automáticos.


## 18.0.1.0.4 — Análisis de stock (getstockmov)

- Añade la pestaña/menú **Análisis de stock** para Administrador y Gerente de ventas.
- El origen de datos se selecciona por ID en Administración → Configuración API → **API de análisis de stock (getstockmov)**.
- Usa exclusivamente los campos JSON `Stock`, `producto`, `nProducto`, `Bodega`, `nBodega`, `nLinea`, `Marca`, `Proveedor`, `Fecha`, `Dias`, `Ingresos`, `Frecuencia`. **No usa** `Costo`, `Linea` ni `Ventas`.
- Conserva todo el histórico anterior hasta que el endpoint devuelva una instantánea completa y válida; entonces actualiza los registros atómicamente.
- El botón de actualización de Analytics Sales también consulta getstockmov si se vinculó; el cron independiente consulta la API a diario.
- Ranking por Frecuencia con paginación de 50 filas, y gráficos/indicadores sobre todos los ítems filtrados. Exportación CSV sin campos excluidos.
- Supervisor y Tienda no ven la pestaña y tampoco pueden invocar el método de reporte.
- Los gerentes solo ven filas con `nBodega` que coincida con un `nlocal` autorizado, o bodegas vinculadas a establecimientos cuyos locales estén todos asignados al gerente. No se expone información de otras tiendas; si los nombres no coinciden, hay que revisar la relación bodega/local.
- No incluye valores de demostración en Odoo; la pestaña muestra datos exclusivamente de getstockmov.

## Corrección 18.0.1.0.6 — getstockmov con Fecha vacía

- La API puede devolver `Fecha` vacía, ausente o `null`. En esos casos se conserva el ítem sin fecha en vez de rechazar toda la sincronización.
- La tabla presenta `—` cuando la fecha no está informada. Se mantienen los valores originales de `Dias`, `Stock`, `Ingresos` y `Frecuencia`.
- Las fechas no vacías que no tengan un formato válido continúan produciendo un error y no sustituyen la instantánea anterior.
- Sin cambios en las APIs de ventas ni en los perfiles y su alcance por local.

## Corrección 18.0.1.0.7 — Fecha requerida y último movimiento en diagramas

- El campo `Fecha` de la API getstockmov es obligatorio; valores ausentes, vacíos o `null` generan un error preciso con el número de fila. Se conserva la instantánea anterior si la API contiene algún registro sin Fecha; no se fabrican fechas.
- **Ranking de productos por movimiento**: la columna «Último movimiento» muestra la fecha que llegó en `Fecha`.
- **Productos con más movimientos**: muestra la fecha del último movimiento debajo del producto.
- Nuevo gráfico **«Último movimiento por producto»** con los 10 registros más recientes por Fecha y la fecha máxima de toda la consulta, respetando filtros y locales autorizados. Se calcula en el backend sobre todos los ítems filtrados, sin depender de la primera página del ranking.
- Si una sincronización de la v0.6 dejó registros históricos sin Fecha, se avisa cuántos hay. Solo una API válida podrá completarlos; no se alteran sus fechas automáticamente al actualizar el complemento.
- `Dias` sigue siendo un dato distinto, utilizado únicamente en el análisis de antigüedad. Se mantiene sin cambios el resto de los indicadores y los perfiles.

## Corrección 18.0.1.0.8 — Ingresos ausentes en getstockmov

- `Ingresos` puede llegar vacío o `null` sin que se descarte el producto ni se interrumpa la sincronización; se diferencia de un valor real de cero gracias al campo `income_reported`.
- En la tabla se muestra `Sin dato` y en el CSV la celda queda vacía. El total de Ingresos y su gráfico por marca suman solo valores informados y avisan cuando hay registros faltantes.
- Un Ingresos no vacío pero no numérico sigue provocando una validación de error, sin sustituir la instantánea anterior.
- `Fecha` permanece obligatoria y el alcance por compañía/local no cambia.

## 18.0.1.0.9 — Fechas reales de getstockmov
- Validación realizada con el JSON del endpoint (12.113 registros). La respuesta contiene 73 artículos con `Fecha: null`, `Ingresos: null`, `Dias: 0` y `Frecuencia: 0`. Estos productos se conservan sin inventar fecha o ingresos.
- La columna «Último movimiento» muestra «Sin movimiento registrado» para esos artículos, y el gráfico de movimientos recientes muestra únicamente registros fechados.
- La antigüedad separa los ítems sin último movimiento para no interpretarlos como recientes ni disminuir artificialmente el promedio de días.
- No se importa `Costo`, `Linea` ni `Ventas`. Los permisos siguen limitando la pestaña a Administrador y Gerente de ventas.


## 18.0.1.0.10 — Desplazamiento del reporte

- Corrige el scroll vertical de la accion cliente **Analisis de stock** bajo el contenedor de Odoo 18.
- Permite bajar del ranking a indicadores y diagramas sin recortar el contenido.
- Mantiene el scroll interno del ranking y la carga paginada de 50 productos.
- No cambia datos, APIs, permisos, filtros ni otros reportes.


## 18.0.1.0.11 — Limpieza visual del Análisis de stock

- Quita los tres bloques informativos sobre el ranking, las fechas no informadas y los ingresos no informados.
- Quita el texto de la fuente/API al pie del reporte.
- Corrige a blanco los títulos principales y los encabezados de gráficos para evitar que los estilos globales de Odoo los hagan ilegibles sobre fondo oscuro.
- Cambia el aviso «Parcial: faltan datos de la API» por el texto discreto «Unidades informadas». No convierte valores nulos a cero: los totales de ingresos siguen sumando únicamente cantidades recibidas y los productos se mantienen en stock/ranking.
- Sin cambios en sincronización, seguridad, permisos, gráficas, filtrado, paginación o el módulo principal.

## 18.0.1.0.12 — Indicadores de Análisis de stock

- Se eliminan únicamente las tres tarjetas de resumen «Movimientos (Frecuencia)», «Antigüedad promedio» (incluido «Solo con último movimiento registrado») e «Ítems con 90+ días».
- Se mantienen las tarjetas «Productos únicos», «Stock total» e «Ingresos», todos los gráficos de frecuencia y antigüedad, ranking, filtros, exportación, APIs y permisos.


## 18.0.1.0.13 — Exportar CSV y títulos del análisis de stock

- Sitúa **↓ Exportar CSV** en la cabecera superior, igual que en Análisis de ventas, con el mismo estilo de botón violeta. Se conserva el exportador de stock, sus columnas, filtros y la descarga de todos los registros.
- Retira por completo los encabezados **Indicadores generales de stock** y **Gráficos y distribución**, junto con sus textos descriptivos. Las tarjetas y los gráficos permanecen intactos.
- No modifica backend, getstockmov, seguridad, permisos ni el módulo principal analytics_sales.


## 18.0.1.0.14 — Últimos movimientos más antiguos

- El gráfico «Último movimiento por producto» presenta los **10 productos con la Fecha de último movimiento más antigua** (del más antiguo al menos antiguo), en lugar de los 10 más recientes.
- La selección se calcula sobre **todos los productos filtrados y autorizados**; no se limita a las primeras 50 filas del ranking por Frecuencia.
- Los productos sin Fecha siguen en el ranking general, pero se excluyen de este gráfico porque no puede determinarse su antigüedad.
- La tarjeta superior muestra la fecha del movimiento más antiguo de la selección, y las barras más largas corresponden a los movimientos más antiguos.
- Sin cambios en `getstockmov`, sincronización, exportación, otros gráficos ni reglas de acceso.


## 18.0.1.0.15 — Fechas reales en la antigüedad del ranking

- En el ranking de productos por movimiento, la columna **Antigüedad (fecha)** muestra la fecha real del último movimiento (`Fecha`) en formato DD/MM/AAAA, no etiquetas como `0–60 días`, `61–89 días` o `90+ días`.
- Se suprime la columna duplicada **Último movimiento** porque esa fecha se presenta ahora en **Antigüedad (fecha)**. Se conserva la columna **Días** que llega de la API.
- Se elimina por completo el cuadro **Último movimiento por producto** (10 registros más antiguos).
- Se mantiene el orden por Frecuencia, la paginación de 50 productos, los demás gráficos, filtros, CSV, permisos y sincronización getstockmov.
- Los productos con Fecha nula muestran «Sin movimiento registrado», sin asignar una fecha artificial.


## 18.0.1.0.16 — Movimientos por bodega

- Sustituye únicamente el gráfico «Antigüedad del inventario» por «Movimientos por bodega».
- Cada bodega presenta la suma de `Frecuencia` de todos los productos filtrados, ordenada de mayor a menor.
- La agrupación usa código y nombre de bodega y respeta el alcance del gerente, compañía y filtros; no se limita a los primeros 50 ítems.
- Mantiene sin cambios ranking, otras visualizaciones, API getstockmov y exportación CSV.

## 18.0.1.0.17 — Siete gráficos de Análisis de stock

- **Ranking de marcas con mayor stock** y **Top 10 bodegas con mayor stock** muestran unidades y porcentaje del stock de la selección. Las barras se escalan respecto al mayor valor de cada ranking.
- **Comparativo de stock y movimientos por bodega** permite ordenar por stock, frecuencia o unidades ingresadas. Cada columna tiene su propia escala. Si una bodega carece de ingresos informados, aparece «Sin dato».
- **Ranking de productos por ingresos de unidades** y **Productos con mayor stock** agrupan por código de producto en todas las bodegas seleccionadas. El ranking de ingresos considera solo los valores informados. Ambos muestran la última fecha conocida de los registros incluidos.
- **Productos con stock bajo y movimientos frecuentes** se calcula por producto y bodega. Empieza con stock de hasta 2 unidades y frecuencia desde 10. Los dos límites se ajustan en el gráfico para la consulta actual. Limpiar filtros restaura los valores iniciales.
- **Productos con stock y sin movimientos** muestra las combinaciones de producto y bodega con stock positivo y frecuencia cero, ordenadas por unidades. El mismo código puede tener movimientos en otra tienda.
- Los cuatro gráficos de productos cargan bloques de 50 al desplazarse. Todas las páginas vuelven a comprobar compañía, perfil, locales y filtros.

Para actualizar desde la versión anterior, sustituye la carpeta del complemento, reinicia Odoo y actualiza **Analytics Sales - Gerente de Ventas** en Aplicaciones. Recarga el navegador. Los gráficos utilizan los datos de stock ya sincronizados.

## 18.0.1.0.19 — Seis gráficos para gerencia

El ranking de productos por movimiento sigue al inicio. Debajo aparecen el comparativo por bodega, los tres indicadores y el comparativo por marca. Los comparativos permiten ordenar de forma independiente por stock, frecuencia o unidades ingresadas. El porcentaje bajo cada cantidad de stock corresponde a su participación en el total filtrado autorizado.

Los cuatro gráficos restantes muestran ingresos por producto, productos con mayor stock, stock bajo con movimientos frecuentes y stock positivo sin movimientos. Se mantienen los filtros, la carga por bloques, los límites ajustables de la alerta y la exportación CSV.

## 18.0.1.0.22 — Análisis de stock

Se retiraron la alerta de stock bajo, sus dos selectores y su consulta. Se conservan el ranking principal, el comparativo por bodega, los tres indicadores y los gráficos de ingresos por producto, productos con mayor stock y productos con stock y sin movimientos. Este último ocupa el ancho de la fila.
