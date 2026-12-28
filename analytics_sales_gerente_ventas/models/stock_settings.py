# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class AnalyticsStockSettings(models.Model):
    _inherit = 'analytics.sales.settings'

    stock_api_id = fields.Selection(
        selection='_available_api_records', string='API de análisis de stock (getstockmov)',
        help='Seleccione la API de getstockmov existente en API Administrator. No se modifican sus credenciales.')

    @api.model
    def _available_api_records(self):
        options = super()._available_api_records()
        saved = self.env['analytics.sales.sync'].sudo()._saved_binding(
            self.env.company, 'stock_api_id', 'api_stock_id')
        if saved and saved != '0' and saved not in dict(options):
            options.append((saved, _('API guardada [ID %s] (no disponible)') % saved))
        return options

    @api.model
    def default_get(self, names):
        values = super().default_get(names)
        if 'stock_api_id' in names:
            saved = self.env['analytics.sales.sync'].sudo()._saved_binding(
                self.env.company, 'stock_api_id', 'api_stock_id')
            if saved is not None:
                values['stock_api_id'] = saved if saved != '0' else False
        return values

    def _save_stock_binding(self):
        sync = self.env['analytics.sales.sync'].sudo()
        config = self.env['ir.config_parameter'].sudo()
        for rec in self:
            if rec.company_id != self.env.company:
                raise AccessError(_('La configuración corresponde a otra compañía.'))
            value = rec.stock_api_id
            if value:
                # Valida existencia, estado y compañía, igual que otras APIs.
                try:
                    record_id = int(value)
                except (ValueError, TypeError) as error:
                    raise ValidationError(_('ID de getstockmov inválido.')) from error
                sync._api_record_by_id(rec.company_id, record_id)
                linked = {str(rec[k] or '') for k in ('annual_api_id', 'monthly_api_id', 'warehouse_api_id')}
                if str(value) in linked:
                    raise ValidationError(_('Seleccione un registro API distinto para getstockmov.'))
            config.set_param('analytics_sales.api_stock_id.%s' % rec.company_id.id,
                             value or '0')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if any('stock_api_id' in vals for vals in vals_list):
            records._save_stock_binding()
        return records

    def write(self, vals):
        result = super().write(vals)
        if 'stock_api_id' in vals:
            self._save_stock_binding()
        return result

    def action_sync_stock_now(self):
        self.ensure_one()
        self._check_settings_company()
        result = self.env['analytics.sales.sync'].action_sync_stock_now()
        if result.get('error'):
            return {'type': 'ir.actions.client', 'tag': 'display_notification',
                    'params': {'title': _('Error en getstockmov'), 'message': result['error'],
                               'type': 'danger', 'sticky': True}}
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': _('Análisis de stock actualizado'),
                           'message': _('%s filas de stock consultadas.') % result['rows'],
                           'type': 'success', 'sticky': False}}

    def action_verify_links(self):
        response = super().action_verify_links()
        record = self.env['analytics.sales.sync'].sudo()._configured_stock_api(
            self.env.company, raise_missing=False)
        label = self.env['analytics.sales.sync'].sudo()._api_label(record) if record else _('SIN API SELECCIONADA')
        params = response.get('params', {})
        params['message'] = (params.get('message') or '') + '\n' + _('Stock (getstockmov): %s') % label
        return response
