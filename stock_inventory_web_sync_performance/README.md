# Inventario Web API - Optimización de rendimiento (Odoo 18)

Extensión independiente para `stock_inventory_web_sync` **18.0.1.17.0**, analizado del ZIP entregado. No sustituye ni edita ese módulo. No crea cron, menús, campos, tablas ni endpoints. Desde 18.0.1.1.0 crea almacenes faltantes mediante el ORM nativo. Instalar en una copia de la base antes de producción.

## Qué hace

- Hereda `stock.inventory.web.sync`; llama a `super().sync_api` para preservar descarga, selección de endpoints, empresas, duplicados, productos archivados, creación, precios, stock cero, bodegas, reservas, lotes/series, ajustes nativos y estadísticas finales. No modifica imágenes ni URLs de imágenes.
- Mantiene los lotes originales de 250 registros de entrada. Ejecuta la importación en un cursor propio; confirma cada lote tras el cierre de los savepoints de producto y del historial. El cursor de la solicitud y el savepoint externo original nunca se confirman desde esta extensión. Si se interrumpe, quedan guardados los lotes anteriores, el actual se revierte si no fue confirmado. La siguiente ejecución descarga y revisa el catálogo entero; no hay reanudación exacta ni cola persistente.
- Impide otra ejecución concurrente de `sync_api` del mismo módulo en la misma base mediante un advisory lock transaccional en el cursor llamador (incluye cron y botón manual). Se omite la segunda ejecución y se contabiliza una advertencia. Bloqueo conservador por base, porque puede haber plantillas compartidas. El bloqueo se libera al terminar la transacción llamadora; no usa bloqueos de sesión ni requiere limpieza manual. No bloquea cron de otros módulos.
- Agrupa la lectura ORM de datos de producto y plantilla en cada lote. Limita la invalidación de caché ORM de cantidades a los quants que se vuelven a consultar después de un ajuste. No escribe cantidades directamente en SQL.
- Mantiene `inventory_web_last_sync` para los productos que el padre deja pendientes, con un UPDATE SQL limitado a ese campo y a sus IDs (sin modificar `write_date`/`write_uid`); sincroniza caché y notifica dependencias ORM. Los cambios reales continúan usando ORM. Este UPDATE todavía escribe en PostgreSQL; no es una eliminación total de escrituras. Si falla, se usa la implementación original. Puede desactivarse si otros módulos dependen de los hooks `write()` de fecha de revisión. No evita cambios de `write_date` por modificaciones reales, ni garantiza que la caché de imágenes se mantenga en todos los casos.
- Omite historial individual y logs de servidor de productos cuyo resultado sea `unchanged`, conservando los contadores originales. Conserva detalle de productos creados, actualizados, con advertencias y errores, incluidos sus precios y bodegas. No elimina registros históricos previos.
- Registra `LOTE_CONFIRMADO`, `FIN_CONFIRMADO`, `OMITIDA_OCUPADA` y `INTERRUMPIDA`; mantiene el progreso original. Mientras se ejecuta, la cabecera del historial queda en advertencia, con lotes confirmados; el padre establece el estado y los contadores exactos al finalizar. Si se termina abruptamente, puede quedar el último estado de advertencia (no éxito).
- Pausa por defecto de 0,10 segundos después de cada commit, sin bloqueos de escritura del cursor de trabajo durante esa pausa. No limita CPU ni disco por sí sola.

## Creación automática de almacenes (18.0.1.1.0)

- Examina los códigos `Bodegas[].Bodega` de los productos descargados correctamente, incluyendo `StockBodega=0`. Solo crea códigos con una cantidad válida, finita y no negativa y un SKU no vacío. Normaliza espacios exteriores y mayúsculas; no trunca códigos de más de 5 caracteres ni admite espacios interiores.
- Después de descargar todos los endpoints, antes de precargar ubicaciones y procesar productos, crea una sola vez cada código faltante en la empresa Odoo de API Administrator. Por ejemplo `ANT` crea `name=Almacén ANT`, `code=ANT`. Usa `stock.warehouse.create()` nativo, que genera ubicaciones, rutas y tipos de operación con la configuración predeterminada de Odoo. No añade el almacén a la selección de bodegas de precio público ni altera precios.
- No modifica almacenes existentes ni reactiva archivados. Si un código ya existe pero el padre no puede resolverlo, se omite con advertencia. Un error individual de creación se revierte mediante savepoint y no impide intentar las demás bodegas. Los almacenes creados quedan disponibles en la misma corrida, conservando las reglas del padre (incluido StockTotal=0 y restricciones de stock). Los registros se confirman con los lotes originales.
- Registra `BODEGA_CREADA`, `BODEGA_OMITIDA` y `BODEGA_CREACION_ERROR` y añade notas al resumen. Los contadores de productos no cuentan almacenes. Crear nuevos almacenes puede activar los ajustes nativos de ubicaciones/multialmacén. La dirección y operaciones quedan según los valores por defecto de Odoo; revisar si se necesita personalización.
- Para actualizar desde 18.0.1.0.0, desactivar el cron, dejar finalizar ejecuciones, respaldar, sustituir únicamente la extensión, reiniciar Odoo y actualizar la aplicación. No es necesario actualizar el padre. Desinstalar la extensión no elimina los almacenes creados.

## Instalación

1. Dejar terminar la sincronización actual; desactivar temporalmente el cron original. Verificar que no exista una ejecución manual activa. Respaldar la base.
2. Extraer la carpeta `stock_inventory_web_sync_performance` en un directorio existente de `addons_path`.
3. Reiniciar el servicio Odoo 18, activar modo desarrollador, Aplicaciones > Actualizar lista de aplicaciones. Quitar el filtro Aplicaciones, buscar `stock_inventory_web_sync_performance` e instalar. Verificar que el módulo original permanezca instalado.
4. Reactivar el cron original con la frecuencia configurada (30 minutos por defecto en una instalación nueva del módulo base). No crear un cron adicional. Probar con una sincronización controlada en una copia de la base.
5. Revisar logs y tiempos de respuesta web. Ejemplo: `tail -f /var/log/odoo18/odoo.log | grep --line-buffered -E 'INV_WEB_PERF|INV_WEB_SYNC.*(PROGRESO|API_FIN|ERROR)'` (ajustar ruta).

## Parámetros opcionales

Ajustes > Técnico > Parámetros > Parámetros del sistema. Crear solo si se quiere modificar el valor por defecto. Prefijo completo `stock_inventory_web_sync_performance.`

| Clave (agregar prefijo) | Default | Uso |
|---|---|---|
| `keep_unchanged_history` | False | True conserva el historial por SKU sin cambios. |
| `full_server_audit` | False | True restaura los logs detallados originales. |
| `preserve_write_date` | True | False restaura el write ORM de la fecha de sincronización. |
| `auto_create_warehouses` | True | False desactiva la creación automática; no borra almacenes. |
| `pause_seconds` | 0.10 | Entre 0 y 5 segundos por lote; 0 desactiva la pausa. |

No se crean ni se modifican parámetros automáticamente. Las modificaciones de parámetros se aplican en la próxima llamada. La extensión no cambia los decimales de precios, el intervalo de cron, los límites de tiempo ni los workers del servidor.

## Verificación y limitaciones

Comparar una corrida del original y otra de esta extensión con el mismo JSON y base de prueba. Verificar `API_FIN`/`FIN_CONFIRMADO`, duración, contadores, precios, stock de varias bodegas (incluidos ceros), duplicados, reservas y productos archivados. Ejecutar dos sincronizaciones a la vez y verificar `OMITIDA_OCUPADA`. Simular una excepción entre lotes en pruebas y verificar que solo los lotes confirmados quedan guardados. Comparar `write_date` e `inventory_web_last_sync` de un producto sin cambios y los tiempos de respuesta del sitio durante el cron.

La transacción por lote sacrifica atomicidad del catálogo completo: por un periodo coexistirán productos actualizados y pendientes. Un proceso manual sigue siendo síncrono y puede superar el límite HTTP. El cursor adicional requiere una conexión PostgreSQL disponible; la transacción llamadora conserva el bloqueo advisory hasta terminar. Los recursos físicos siguen compartidos. Si la API cambia durante la importación, se usa el snapshot descargado por el módulo original; las siguientes ejecuciones vuelven a reconciliar. No se garantiza una duración menor a una hora sin medición real. No se ha validado con un servidor Odoo y PostgreSQL en ejecución en este entorno. Adaptado a Odoo 18 por inspección del ZIP y del código nativo; si el padre cambia su flujo de lotes, revisar los hooks antes de actualizar.

## Reversión

Desactivar el cron y dejar terminar cualquier sincronización. Desinstalar solo `stock_inventory_web_sync_performance` y reactivar el cron original. Los datos comerciales confirmados y los historiales previos permanecen. Los historiales sin cambios que se omitieron no se regeneran. Los parámetros del sistema creados manualmente pueden eliminarse si se desea.
