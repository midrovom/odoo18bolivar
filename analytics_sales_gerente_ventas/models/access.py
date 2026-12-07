# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class AnalyticsSalesUserAccess(models.Model):
    _inherit = 'analytics.sales.user.access'

    role = fields.Selection(
        selection_add=[('gerente_ventas', 'Gerente de ventas')],
        ondelete={'gerente_ventas': lambda records: records.write({'role': 'supervisor'})},
    )
    establishment_ids = fields.Many2many(
        'analytics.sales.establishment',
        'analytics_sales_access_establishment_rel',
        'access_id', 'establishment_id',
        string='Establecimientos',
        domain="[('company_id', '=', company_id)]",
        help='Seleccionar un establecimiento completa sus locales. Los locales sin establecimiento siguen permitidos.',
    )

    @api.constrains('establishment_ids', 'company_id')
    def _check_establishment_companies(self):
        for profile in self:
            if profile.establishment_ids.filtered(lambda e: e.company_id != profile.company_id):
                raise ValidationError(_('Los establecimientos deben pertenecer a la compañía del perfil.'))

    def _related_establishments(self, company, locals_):
        if not locals_:
            return self.env['analytics.sales.establishment'].browse()
        return self.env['analytics.sales.establishment'].search([
            ('company_id', '=', company.id), ('local_ids', 'in', locals_.ids),
        ])

    def _locals_for_establishments(self, company, establishments, current_locals):
        """Respect chosen establishments while retaining standalone nlocal records."""
        related = self._related_establishments(company, current_locals)
        # A manual local that belongs to no establishment must never be lost.
        linked_local_ids = set(related.mapped('local_ids').ids)
        standalone = current_locals.filtered(
            lambda local: local.company_id == company and local.id not in linked_local_ids)
        selected = establishments.filtered(lambda est: est.company_id == company)
        return standalone | selected.mapped('local_ids').filtered(
            lambda local: local.company_id == company)

    @api.onchange('establishment_ids')
    def _onchange_establishment_ids(self):
        for profile in self:
            company = profile.company_id or self.env.company
            if set(profile.establishment_ids.ids) == set(
                    self._related_establishments(company, profile.local_ids).ids):
                # An onchange initiated by local_ids can also update this field.
                # Do not grant sibling locales merely because their establishment
                # was displayed automatically after selecting a single locale.
                continue
            profile.local_ids = self._locals_for_establishments(
                company, profile.establishment_ids, profile.local_ids)

    @api.onchange('local_ids')
    def _onchange_local_ids(self):
        for profile in self:
            company = profile.company_id or self.env.company
            # Selecting one local must NOT automatically authorize every sibling
            # of its establishment; the location selection remains authoritative.
            profile.establishment_ids = self._related_establishments(company, profile.local_ids)

    def _sync_establishments_from_locals(self):
        for profile in self:
            expected = profile._related_establishments(profile.company_id, profile.local_ids)
            if set(expected.ids) != set(profile.establishment_ids.ids):
                super(AnalyticsSalesUserAccess, profile).write({
                    'establishment_ids': [fields.Command.set(expected.ids)],
                })

    @api.model_create_multi
    def create(self, vals_list):
        expanded = []
        for original in vals_list:
            vals = dict(original)
            # Support server-side creations from establishment selection alone.
            if 'establishment_ids' in vals and 'local_ids' not in vals:
                transient = self.new({'establishment_ids': vals['establishment_ids']})
                company = self.env['res.company'].browse(vals.get('company_id') or self.env.company.id)
                if transient.establishment_ids.filtered(lambda e: e.company_id != company):
                    raise ValidationError(_('Los establecimientos deben pertenecer a la compañía del perfil.'))
                vals['local_ids'] = [fields.Command.set(
                    transient.establishment_ids.mapped('local_ids').filtered(
                        lambda local: local.company_id == company).ids)]
            expanded.append(vals)
        created = super().create(expanded)
        created._sync_establishments_from_locals()
        return created

    def write(self, vals):
        # If only establishments change via ORM, preserve ungrouped locals.
        # When local_ids is explicitly supplied (form onchanges or APIs), that
        # selection wins, so choosing one nlocal won't grant all sibling locals.
        result = super().write(vals)
        if 'local_ids' in vals or 'establishment_ids' in vals:
            for profile in self:
                if 'establishment_ids' in vals and 'local_ids' not in vals:
                    desired = profile._locals_for_establishments(
                        profile.company_id, profile.establishment_ids, profile.local_ids)
                    if set(desired.ids) != set(profile.local_ids.ids):
                        super(AnalyticsSalesUserAccess, profile).write({
                            'local_ids': [fields.Command.set(desired.ids)],
                        })
                profile._sync_establishments_from_locals()
        return result

    @api.model
    def _initialize_establishment_links(self):
        """Backfill the labels for already configured profiles without changing locals."""
        if not self.env.su:
            self.env['analytics.sales.security'].check_admin()
        self.env.cr.execute('''
            INSERT INTO analytics_sales_access_establishment_rel (access_id, establishment_id)
            SELECT DISTINCT profile.id, establishment.id
            FROM analytics_sales_user_access AS profile
            JOIN analytics_sales_access_local_rel AS profile_local
                ON profile_local.access_id = profile.id
            JOIN analytics_sales_local AS local_rec ON local_rec.id = profile_local.local_id
            JOIN analytics_sales_establishment_local_rel AS establishment_local
                ON establishment_local.local_id = local_rec.id
            JOIN analytics_sales_establishment AS establishment
                ON establishment.id = establishment_local.establishment_id
            WHERE establishment.company_id = profile.company_id
              AND local_rec.company_id = profile.company_id
            ON CONFLICT DO NOTHING
        ''')
        return True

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
