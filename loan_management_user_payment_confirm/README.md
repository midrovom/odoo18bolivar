# Gestión de planes - Solicitudes propias y confirmación de pago

Complemento independiente para **Odoo 18**, versión **18.0.1.9.0**. Depende de `loan_management_payment_center` y `loan_management_visibility` y no modifica sus archivos.

## Solicitud de plan

El menú `Plan > Solicitud de plan` conserva la acción nativa. Únicamente para usuarios del grupo `advanced_loan_management.loan_management_group_user` que no tengan también el perfil Manager ni Contabilidad, se aplica en esa pantalla el dominio:

- `create_uid = usuario conectado`
- `state != disbursed` (oculta los planes «Generado»)

Los demás perfiles mantienen la vista original sin cambios. **No se modifica ninguna regla de acceso global** para conservar las consultas de préstamos generados desde `Pago`.

## Confirmación de pago

Antes del pago, tanto el botón del calendario nativo como el de `Registrar Pago` abren el diálogo **Confirmar pago**. Se muestran la cuota, el cliente y el total, seguido de únicamente dos botones:

- **Continuar:** comprueba de nuevo permisos y estado de la cuota, y ejecuta el método heredado original `action_pay_emi()` con la auditoría y validaciones existentes.
- **Cancelar:** cierra la ventana **sin ejecutar el pago**.

Se eliminó la pregunta «¿Desea continuar con el pago?» y las opciones Sí/No por ser redundantes. La confirmación ya no exige seleccionar una casilla.

## Instalación

1. Actualizar solamente `loan_management_user_payment_confirm` a 18.0.1.9.0.
2. Reiniciar Odoo, actualizar el complemento en Aplicaciones y refrescar el navegador.
3. Verificar la ventana y los dos botones en una base de pruebas.

Verificación: sintaxis de Python, validez XML y ZIP, y análisis estático de las dos rutas. No se ejecutó contra un servidor Odoo 18 real.

## Límite configurable de préstamos simultáneos (16.0.1.7.0)

**Gestión de planes → Configuración** permite al administrador ajustar
**Máximo de préstamos simultáneos por cliente y usuario**. Valor inicial: **3**;
por ejemplo, puede cambiarse a **6** y guardar sin modificar código.

El control cuenta las solicitudes activas del **mismo cliente y del mismo
usuario creador** (`create_uid`), independientemente de los créditos de otros
usuarios. Conserva la definición nativa de préstamos en curso: no cuentan
**Pendiente (draft)**, **Rechazado** ni **Cerrado**. El límite se verifica al
crear nuevas solicitudes y al convertir un borrador en préstamo activo.
Los créditos existentes no se eliminan ni alteran por modificar el ajuste.

La sustitución del bloqueo nativo de un solo préstamo se limita a la consulta
interna de `create()`; el resto del flujo nativo, las secuencias y los módulos
heredados conservan su ejecución normal. Sin cambios en permisos de
Contabilidad, visibilidad de User ni confirmación de pagos.

## Acceso directo a Configuración (16.0.1.8.0)

El menú **Gestión de planes → Configuración** abre directamente la pantalla
nativa de configuración, con **Máximo de préstamos simultáneos por cliente y
usuario** y los ajustes preexistentes del nativo. El submenú redundante
**Ajustes** queda desactivado (no eliminado). No se cambia el parámetro
existente ni la lógica del límite por usuario y cliente.

## Migración a Odoo 18 (18.0.1.9.0)

Se adaptan el API ORM de búsqueda y creación, los controles de acceso, la
vista de lista y la estructura de configuración. No se cambian los menús,
parámetros, identificadores técnicos, reglas de negocio ni textos de usuario.

Requisitos: `advanced_loan_management`, `loan_management_payment_center` y
`loan_management_visibility` compatibles con Odoo 18. Se conservan los
identificadores XML y campos de esas dependencias utilizados en el original.
Como no se adjuntaron sus fuentes, debe comprobarse la coincidencia de sus
identificadores, campos, métodos y dominio del bloqueo nativo en una base
de pruebas antes de instalar en producción.
