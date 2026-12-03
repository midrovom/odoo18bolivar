# Inicio de sesión clásico | Odoo 18

Nombre técnico: `web_login_classic`. Versión: `18.0.1.0.0`.

## Instalación

1. Descomprimir el ZIP en una ruta de addons personalizados.
2. Reiniciar Odoo y actualizar la lista de aplicaciones en modo desarrollador.
3. Quitar el filtro Aplicaciones, buscar `web_login_classic` e instalar.
4. Cerrar sesión y abrir o recargar `/web/login`.

No requiere dependencias externas. Se instala en cada base de datos donde se desee aplicar.

## Funcionamiento

- Extiende `ir.http` y devuelve `quick_login=False` tanto para backend como frontend.
- El JavaScript nativo de Odoo 18 elimina la clave `web.lastConnectedUser` del almacenamiento local y deja de guardar nuevas cuentas de acceso rápido.
- Hereda `web.login`: desactiva el componente selector y mantiene visible el formulario, con el usuario vacío en nuevas visitas GET. Conserva el usuario tras un intento POST fallido para corregir la contraseña. No modifica la validación de credenciales, CSRF, MFA, sesiones ni permisos.
- Solicita al navegador no autocompletar el formulario. Los navegadores y gestores de contraseñas pueden ignorar `autocomplete=off`; se debe desactivar su autocompletado o borrar las credenciales guardadas si se necesita que los campos se escriban manualmente.
- No modifica el parámetro de sistema `web.quick_login`; al desinstalar se recupera el comportamiento que tenga configurado la base de datos. Los nombres eliminados del almacenamiento local no se recuperan.
- El cambio se aplica al formulario estándar de acceso, incluyendo el portal que lo utilice, no a formularios POS o personalizados independientes. En enlaces GET que incluyan un usuario, tampoco se mostrará precargado en el formulario estándar.
- En instalaciones con varias bases compartiendo un mismo origen web, una base sin el módulo y con Quick Login activo puede volver a guardar usuarios en el navegador; instalarlo en todas las bases donde se desee desactivar.

## Pruebas recomendadas

1. Iniciar sesión con usuario A y cerrar sesión. Verificar que el formulario está visible y vacío (sin autocompletado del navegador).
2. Repetir con usuario B. Verificar que no aparece el selector ni avatares.
3. En DevTools > Application > Local Storage, verificar que la clave `web.lastConnectedUser` desaparece después de cargar el cliente.
4. Ingresar una contraseña incorrecta y comprobar que se conserva el mensaje de error y el usuario escrito; ingresar luego la correcta.
5. Probar acceso al portal, recuperación de contraseña y MFA si están instalados, así como un enlace de redirección a un documento.

Validación realizada: sintaxis Python/XML y comprobación de selectores y lógica con datos simulados. No se ejecutó en un servidor Odoo real; probar primero en una base de pruebas.

## Alternativa nativa

Si solo se necesita desactivar el selector de usuarios, Odoo 18 ya dispone de `web.quick_login` (valor `False`), en Ajustes > Técnico > Parámetros del sistema. El módulo añade el control del formulario y evita el prellenado de usuario de la sesión incluso si el parámetro cambia.
