# -*- coding: utf-8 -*-
"""Permite refrescar datos de la compañía a todos los perfiles del panel.

La actualización ejecuta las APIs configuradas para la compañía activa; no
modifica su configuración ni cambia el alcance del dashboard de cada usuario.
"""

from odoo import api, models, _
from odoo.exceptions import AccessError


class AnalyticsSalesSync(models.AbstractModel):
    _inherit = 'analytics.sales.sync'

    @api.model
    def action_sync_now(self):
        # Verificar el perfil real y los locales con el usuario de la sesión,
        # ANTES de elevar privilegios exclusivamente para importar las APIs.
        role, local_ids = self.env['analytics.sales.security'].get_role_and_scope()
        if role == 'administrador':
            return super().action_sync_now()
        if role not in ('tienda', 'supervisor', 'gerente_ventas') or not local_ids:
            raise AccessError(_('No tiene un perfil de Analytics Sales autorizado para actualizar información.'))

        company = self.env.company
        # Los procesos internos ya son utilizados por los cron. Se invocan con
        # sudo solo después de comprobar el perfil y sin exponer esos permisos
        # a las acciones públicas de configuración/importación manual.
        service = self.sudo().with_company(company)
        sales_results = [service._run(company, 'api', kind) for kind in ('annual', 'monthly')]
        warehouse_result = service._run_warehouse(company)

        # No revelar a un perfil limitado totales globales, IDs de endpoints,
        # detalles internos de API ni costos de tiendas ajenas. El usuario solo
        # verá sus propios datos al volver a consultar el dashboard protegido.
        any_error = any(item.get('error') for item in sales_results + [warehouse_result])
        return {'ok': not any_error}
