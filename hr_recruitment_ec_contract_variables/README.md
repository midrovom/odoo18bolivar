# Recruitment EC - Variables dinámicas adicionales

Extensión independiente para Odoo 18, diseñada para el módulo original
`hr_recruitment_ec_contract` 18.0.1.1.0. No reemplaza ese módulo ni requiere
modificar `hr_recruitment_ec_contract_date_filter` o `hr_recruitment_readonly_fields`.

Instalación: copiar esta carpeta al addons_path, reiniciar Odoo, actualizar
la lista de aplicaciones e instalar Recruitment EC - Variables dinámicas adicionales
(quitar el filtro Aplicaciones si es necesario). No instalar encima de la variante
18.0.1.2.0 del módulo principal que ya trae las cinco variables, ni si los mismos
códigos fueron creados manualmente: podrían existir registros duplicados.

Variables (usar con dobles llaves en las plantillas existentes):
- CARGO: nombre del puesto del empleado (`employee_id.job_id.name`).
- SALARIO: parte entera de `wage` en contratos, sin decimales.
- SALARIO_TEXTO: parte entera de `wage` en letras, en USD, sin centavos.
- CENTAVOS: parte decimal de `wage`, en formato NN/100 (incluido 00/100).
- TERMINACION_CONTRATO: `date_end` del contrato, en texto; el módulo original
  lo copia del candidato o calcula su valor si el candidato no indicó fecha.
- DIAS_PRUEBA: `trial_days` de la plantilla vinculada al contrato, en días.
- DURACION_MESES: `duration_months` de la plantilla; 12 = 362 días;
  demás valores = 30 días por mes. No modifica fechas de contrato.

Se oculta sequence en lista y formulario de plantillas por herencia de vistas.
No se modifica el orden interno ni el contenido de plantillas o PDFs existentes.
Los registros nuevos de variables usan noupdate para respetar ediciones posteriores.

Pruebas incluidas: conversión de salarios, fechas y duración. Requiere verificar
instalación y renderizado en una instancia Odoo 18 antes de producción.

Version 18.0.1.1.0: se elimina el fondo turquesa de las variables disponibles
mediante CSS localizado. Se conserva el color de texto del tema, un borde neutro
y la funcionalidad de insercion. Actualizar esta extension y recargar el navegador.

Version 18.0.1.2.0: nueva variable CIUDAD, con valor fijo Guayaquil.

Version 18.0.1.3.0: separa las tres variables del salario. Actualiza solo la
expresion del registro SALARIO original, por su ID externo, sin duplicarlo.
Los importes se redondean a dos decimales solo para presentacion. No se modifica
wage ni el contenido de plantillas existentes. Agregar CENTAVOS a las plantillas
que deban mostrar la fraccion. Si se actualiza el modulo principal, actualizar
tambien esta extension para reaplicar la expresion de SALARIO.

## Versión 18.0.1.4.0

- El formato A4 de **Contrato EC** reduce a 17 mm el margen superior en
  todas las páginas. El diseño externo y la numeración se conservan.
- En el contrato, `{{EMPRESA_NOMBRE}}` y `{{EMPRESA_RUC}}` se toman de
  **Empresa Afiliada** del empleado. Si no hay afiliada se usa su **Compañía**
  y el identificador fiscal de esa misma compañía. Los valores ausentes quedan
  vacíos. Se resuelven tanto al inicio como en las firmas. La plantilla puede
  usar `{{EMPRESA_NOMBRE}} con RUC {{EMPRESA_RUC}}`.

Actualiza esta extensión y comprueba con un paquete de prueba en
**Contratación EC → Paquetes de contratación → Generar / regenerar documentos**.
La actualización no altera el texto ni los PDF ya guardados. Reimprimir usa
el texto anterior. Regenerar un paquete puede sustituir sus adjuntos y
volver a aplicar los datos del candidato al contrato.

## Versión 18.0.1.5.0

En **Contratación EC → Plantillas**, abre la pestaña **Documento**. Usa
**Alineación del texto** encima del editor y guarda la plantilla.

- **Conservar formato** respeta el contenido del editor. Es el valor inicial
  para las plantillas existentes y nuevas.
- **Izquierda**, **Centrado**, **Derecha** y **Justificado** aplican la
  alineación a los párrafos y las listas de todo el cuerpo del documento.
  En modo justificado, la última línea de cada párrafo conserva su ancho natural.
  Los encabezados y celdas de tabla con alineación propia la conservan.

La elección es compartida por quienes usan esa plantilla. No hay que seleccionar
el texto. La vista del editor en navegadores modernos muestra la alineación
elegida. Al generar el documento se aplica a una copia del contenido después
de sustituir las variables. Se puede volver a **Conservar formato** sin perder
las alineaciones originales. El cuerpo del correo no se modifica.

Actualiza la extensión desde Aplicaciones y recarga el navegador. El cambio
se refleja en documentos nuevos o regenerados. Los archivos ya guardados
conservan la presentación anterior hasta que se regeneren.

## Versión 18.0.1.6.0

Se actualiza únicamente el formato A4 de **Contrato EC**. Todas las hojas
reservan 19 mm arriba y 32 mm abajo para el pie y la numeración. El área
de texto comienza a unos 23 mm del borde izquierdo y termina a unos 14 mm
del derecho con el diseño externo del PDF de referencia. Los márgenes de
papel de 14 y 5 mm se suman a los 9 mm laterales que ya aporta ese diseño.
Las distancias visibles pueden variar si cambia el diseño de la compañía
o si la plantilla incluye sangrías o líneas vacías.

Actualiza esta extensión. Para justificar el cuerpo, selecciona **Justificado**
en **Plantillas → Documento → Alineación del texto** y guarda antes de generar
el contrato. Si el texto guardado ya está justificado, basta con volver a
imprimir **Contrato EC** para aplicar los márgenes. Los adjuntos anteriores
no se sobrescriben al actualizar. La tipografía, las demás opciones de
alineación y los otros informes conservan su configuración.

## Versión 18.0.1.7.0

El PDF de **Contrato EC** se imprime sin pie de página, línea divisoria ni
numeración. Se mantienen el encabezado, los cuatro márgenes A4 y el texto
de la plantilla, incluidas las firmas. El margen inferior de 32 mm queda
libre. El cambio se limita a la acción de impresión de **Contrato EC**.

Tras reiniciar Odoo y actualizar la extensión, vuelve a imprimir el contrato
para obtener el PDF sin pie. Los archivos adjuntos guardados antes de la
actualización conservan su contenido.

## Versión 18.0.1.8.0

El margen derecho del papel de **Contrato EC** pasa de 5 a 8 mm en todas
las hojas. A ese valor se suma la sangría del diseño de la compañía.
Los otros tres márgenes, la alineación y la impresión sin pie se mantienen.
Actualiza la extensión y vuelve a imprimir el contrato para ver el cambio.

## Versión 18.0.1.9.0

Solo aumenta el margen derecho de **Contrato EC**, de 8 a 14 mm.
El izquierdo permanece en 14 mm, el superior en 19 mm y el inferior en
32 mm. El texto dispone de 6 mm menos de ancho en cada página, por lo
que pueden cambiar los saltos de línea. La alineación y el encabezado se
conservan. Actualiza la extensión y vuelve a imprimir **Contrato EC**.
Los PDF adjuntos existentes conservan sus márgenes originales.

## Versión 18.0.1.10.0

El informe **Contrato EC** reconoce el bloque final de firmas separado
con espacios, con los rótulos de empleador y trabajador seguidos por
las dos líneas de nombres e identificaciones. Al imprimir, cada firma
ocupa una columna fija. La cédula se centra debajo del nombre del
trabajador, incluso cuando el nombre ocupa varias líneas.

Se usan los datos que ya constan en el texto del contrato. No se modifica
la plantilla, el registro guardado, las firmas ya organizadas en una tabla
ni los demás informes. Tras reiniciar Odoo y actualizar esta extensión,
usa **Contrato PDF** para volver a imprimir. Los archivos PDF adjuntos
anteriores conservan su contenido.

## Versión 18.0.1.11.0

El informe **Contrato EC** usa un diseño de impresión propio para conservar
el espacio del título. Se omiten el encabezado automático de la compañía,
su logotipo y el pie con numeración. El margen superior baja de 19 a 14 mm.
Los márgenes laterales se mantienen en 14 mm. El título queda centrado en
negrita. El cuerpo respeta la alineación seleccionada en la plantilla.
La fuente preferida es Arial. La extensión incluye Liberation Sans como
alternativa de medidas compatibles, con su licencia en `static/src/fonts`.

En el PDF las firmas se sitúan al final de la última página de cada contrato,
incluidas las impresiones en lote. Se usan los 30 mm inferiores para dejar
espacio para firmar y para los nombres y números de identificación.
Se conservan las líneas de firma y se elimina el marco. Se reconoce tanto
el bloque final separado por espacios como la tabla sencilla de dos firmas
del módulo base. Si hay imágenes de firma o anexos, el contenido que no se
reconoce permanece en el cuerpo. En la vista HTML las firmas siguen al texto.

Sustituye la carpeta anterior de esta extensión por la nueva, reinicia
Odoo, actualiza el módulo y vuelve a imprimir con **Contrato PDF**.
Requiere la versión de wkhtmltopdf con Qt parcheado que admite cabeceras
y pies HTML. Los documentos adjuntos existentes no se sobrescriben.

## Versión 18.0.1.12.0

En la última página del contrato, las firmas aparecen en dos columnas
alineadas a la izquierda. Los rótulos **EL/LA EMPLEADOR/A** y
**EL/LA TRABAJADOR/A** van en negrita, sin recuadro ni rayas. Los nombres
se imprimen en mayúsculas. Los datos quedan en negro sobre el papel,
sin resaltado de color.

El rótulo **C.C** se añade a números sin etiqueta, también al RUC del
empleador, como en la referencia. Si la plantilla ya indica C.C, RUC o
pasaporte, se conserva ese texto. Se mantienen los ceros iniciales.
No se sustituyen los valores guardados ni se añaden nombres o números
cuando la plantilla contiene únicamente los rótulos de las firmas.

El papel de Contrato EC reserva 52 mm en la parte inferior. El bloque
de firmas utiliza unos 17 mm de esa reserva en la última hoja. La distancia
visible al borde inferior es de unos 35 mm para nombres de una línea.
La reserva se aplica a todo el informe y puede modificar los saltos de
página. Los márgenes laterales y superior se mantienen en 14 mm.

Actualiza la extensión y vuelve a imprimir con **Contrato PDF**. Los PDF
adjuntos anteriores conservan el formato con que fueron creados.
