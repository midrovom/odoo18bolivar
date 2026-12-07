# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError


class AnalyticsSalesUserAccess(models.Model):
    _inherit = 'analytics.sales.user.access'

    role = fields.Selection(
        selection_add=[('gerente_ventas', 'Gerente de ventas')],
        ondelete={'gerente_ventas': lambda records: records.write({'role': 'supervisor'})},
    )

    def _refresh_user_groups(self, users):
        super()._refresh_user_groups(users)
        manager_group = self.env.ref('analytics_sales_gerente_ventas.group_analytics_sales_gerente_ventas')
        for user in users.sudo():
            is_manager = bool(self.sudo().search_count([
                ('user_id', '=', user.id), ('role', '=', 'gerente_ventas'),
            ]))
            user.write({'groups_id': [(4 if is_manager else 3, manager_group.id)]})


class AnalyticsSalesSecurity(models.AbstractModel):
    _inherit = 'analytics.sales.security'

    @api.model
    def get_role_and_scope(self):
        user, company = self.env.user, self.env.company
        profile = self.env['analytics.sales.user.access'].sudo().search([
            ('user_id', '=', user.id), ('company_id', '=', company.id),
        ], limit=1)
        if not profile or profile.role != 'gerente_ventas':
            return super().get_role_and_scope()
        members = set(user.sudo().groups_id.ids)
        internal = self.env.ref('base.group_user').id
        group = self.env.ref('analytics_sales_gerente_ventas.group_analytics_sales_gerente_ventas').id
        if internal not in members or group not in members:
            raise AccessError(_('El Gerente de ventas necesita su grupo y acceso de usuario interno.'))
        if not profile.local_ids:
            raise AccessError(_('Asigne al Gerente de ventas al menos un local nlocal autorizado.'))
        assigned = profile.local_ids.filtered(lambda loc: loc.company_id == company)
        if len(assigned) != len(profile.local_ids):
            raise AccessError(_('El perfil contiene locales ajenos a la compañía activa.'))
        return 'gerente_ventas', assigned.ids
