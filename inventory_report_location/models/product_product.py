# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_is_zero


class ProductProductInherit(models.Model):
    _inherit = 'product.product'

    def action_pdf(self):
        """PDF para los productos seleccionados, respetando el contexto de stock.

        El contexto ``to_date`` y ``location`` de Odoo determina la cantidad.
        Nunca elevar privilegios para obtener precios o movimientos.
        """
        if not self.env.user.has_group('stock.group_stock_user'):
            raise AccessError(_('No tiene permisos para imprimir reportes de inventario.'))
        if not self:
            raise UserError(_('Seleccione productos para generar el reporte PDF.'))

        # Se conserva solo el stock distinto de cero, como el filtro original.
        products = self.filtered(
            lambda product: product.is_storable and not float_is_zero(
                product.qty_available, precision_rounding=product.uom_id.rounding))
        if not products:
            raise UserError(_('No se encontraron productos con existencias para los filtros seleccionados.'))

        show_cost = not self.env.user.has_group(
            'inventory_report_location.group_inventory_report_location_user')
        rows = []
        total_quantity = 0.0
        total_value = 0.0

        # Los cálculos y la lectura del costo quedan en el servidor. No se lee
        # standard_price para perfiles con costo oculto.
        for product in products:
            quantity = product.qty_available
            cost = round(product.standard_price, 3) if show_cost else 0.0
            stock_value = round(cost * quantity, 3) if show_cost else 0.0
            attributes = [
                '%s: %s' % (attr.attribute_id.name, attr.name)
                for attr in product.product_template_variant_value_ids
            ]
            rows.append({
                'nombre': product.name,
                'referencia': product.default_code or '',
                'atributos': attributes,
                'cantidad': quantity,
                'costo': cost if show_cost else False,
                'valor_stock': stock_value if show_cost else False,
            })
            total_quantity += quantity
            total_value += stock_value

        location_ids = self.env.context.get('location') or []
        if not isinstance(location_ids, (list, tuple)):
            location_ids = [location_ids]
        # Solo imprimir nombres de ubicaciones a las que el usuario puede acceder.
        locations = self.env['stock.location'].search([('id', 'in', location_ids)]) if location_ids else self.env['stock.location']
        location_label = ', '.join(locations.mapped('complete_name')) or _('Todas las ubicaciones')
        to_date = self.env.context.get('to_date')
        if to_date:
            local_dt = fields.Datetime.context_timestamp(
                self, fields.Datetime.to_datetime(to_date))
            date_label = local_dt.strftime('%d/%m/%Y %H:%M')
        else:
            date_label = _('Stock actual')

        data = {
            'productos': rows,
            'total_cantidad': total_quantity,
            'total_valor_stock': round(total_value, 3),
            'show_cost': show_cost,
            'location_label': location_label,
            'date_label': date_label,
            'currency_symbol': self.env.company.currency_id.symbol,
        }
        return self.env.ref(
            'inventory_report_location.report_stock_quantity_history'
        ).report_action(products, data=data)
