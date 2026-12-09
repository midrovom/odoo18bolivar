# CONEDERA | Aviso de privacidad por sitio web (Odoo 18)

## Módulo independiente

**Nombre técnico:** `conedera_privacidad_por_sitio`.

**Depende de:** `custom_web_hr_datos_candidatos` y `website`.

No reemplaza ni edita archivos del módulo de recursos humanos. Hereda su plantilla
`page_terminos_condiciones` y el formulario de `website`.

## Instalación

1. Conservar instalado el módulo original `custom_web_hr_datos_candidatos`.
2. Copiar la carpeta `conedera_privacidad_por_sitio` al addons-path de Odoo 18.
3. Actualizar la lista de aplicaciones e instalar **CONEDERA | Aviso de privacidad por sitio web**.
4. Ir a **Sitio web > Configuración > Sitios web**.
5. Abrir el sitio donde se usa la solicitud de crédito y activar **Mostrar autorización crediticia como política de privacidad**.
6. Guardar y abrir `/terminos-y-condiciones` desde el dominio de ese sitio.

En los sitios **sin el check**, la página sigue mostrando el aviso base para
aspirantes a empleo. El texto de crédito obtiene el nombre desde el campo
`company_id` del sitio web. Cambiar la empresa asociada al sitio en
configuración si aparece “My company 2”.

No se crea otro sitio ni se modifica el envío de correo, OTP o el proceso de registro.
El enlace de términos existente continúa en `/terminos-y-condiciones`.

**Atención:** Si anteriormente instaló una versión *modificada* del módulo base
(`custom_web_hr_datos_candidatos`) que ya cambia la privacidad, ese cambio previo
permanecerá. Para recuperar en los otros sitios exactamente la política original,
restaure el módulo base original (sin desinstalar y previa copia de seguridad)
antes de instalar este complemento.

**Nota legal:** La declaración de autorización crediticia y el artículo 55.1
no necesariamente sustituyen un aviso integral de protección de datos.
Solicitar revisión del asesor legal antes de publicarlos.
