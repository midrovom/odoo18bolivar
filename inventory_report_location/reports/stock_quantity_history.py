# -*- coding: utf-8 -*-
from odoo import _, api, models
from odoo.exceptions import AccessError, UserError


class StockQuantityHistory(models.AbstractModel):
    _name = 'report.inventory_report_location.report_stock_quantity'
    _description = 'Informe de inventario por ubicación y categoría'

    @api.model
    def _get_report_values(self, docids, data=None):
        if not self.env.user.has_group('stock.group_stock_user'):
            raise AccessError(_('No tiene permisos para imprimir este reporte.'))
        data = data or {}
        rows = data.get('productos') or []
        if not rows:
            raise UserError(_('No se encontraron registros para los criterios seleccionados.'))
        # La plantilla solo recibe los campos sensibles para quien puede verlos.
        show_cost = not self.env.user.has_group(
            'inventory_report_location.group_inventory_report_location_user')
        if not show_cost:
            rows = [{k: v for k, v in r.items()
                     if k not in ('costo', 'valor_stock')} for r in rows]
        return {
            'doc_ids': docids,
            'doc_model': 'product.product',
            'docs': self.env['product.product'].browse(docids),
            'options': rows,
            'total_cantidad': data.get('total_cantidad', 0.0),
            'total_valor_stock': data.get('total_valor_stock', 0.0) if show_cost else False,
            'show_cost': show_cost,
            'location_label': data.get('location_label') or _('Todas las ubicaciones'),
            'date_label': data.get('date_label') or _('Stock actual'),
            'currency_symbol': data.get('currency_symbol') or self.env.company.currency_id.symbol,
            'company': self.env.company,
        }
