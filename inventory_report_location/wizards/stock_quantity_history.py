# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import AccessError


class StockQuantityHistoryInherit(models.TransientModel):
    _inherit = 'stock.quantity.history'

    category_ids = fields.Many2many('product.category', string='Categorías')
    location_ids = fields.Many2many(
        'stock.location', string='Ubicaciones',
        domain=[('usage', 'in', ['internal', 'transit'])],
    )
    include_child_locations = fields.Boolean(
        string='Incluir ubicaciones hijas', default=True,
        help='Desmarque para consultar únicamente las ubicaciones seleccionadas.',
    )

    def _apply_inventory_filters(self, action):
        """Conservar el comportamiento nativo de stock.quantity.history."""
        self.ensure_one()
        context = dict(action.get('context') or {})
        domain = list(action.get('domain') or [])
        if self.location_ids:
            # Odoo 18 interpreta location como lista y strict=False como
            # ubicación más sububicaciones. compute_child ya no es utilizado.
            context['location'] = self.location_ids.ids
            context['strict'] = not self.include_child_locations
            context.pop('warehouse_id', None)
        if self.category_ids:
            domain.append(('categ_id', 'child_of', self.category_ids.ids))
        context['search_default_qty_available'] = 1
        action['domain'] = domain
        action['context'] = context
        # El informe de inventario nativo de Odoo 18 ofrece lista y cabecera
        # propias; la vista genérica heredada de versiones viejas no las tiene.
        action['views'] = [
            (self.env.ref('stock.product_product_stock_tree').id, 'list'),
            (self.env.ref('stock.product_form_view_procurement_button').id, 'form'),
        ]
        action['view_mode'] = 'list,form'
        search_view = self.env.ref('stock.product_search_form_view_stock_report')
        action['search_view_id'] = (search_view.id, search_view.name)
        labels = []
        if self.location_ids:
            labels.append(', '.join(self.location_ids.mapped('complete_name')))
        if self.category_ids:
            labels.append(', '.join(self.category_ids.mapped('name')))
        if labels:
            action['display_name'] = '%s - %s' % (
                ' / '.join(labels), action.get('display_name', ''))
        return action

    def open_at_date(self):
        self.ensure_one()
        action = super().open_at_date()  # Odoo 18 establece to_date.
        return self._apply_inventory_filters(action)

    def action_print_inventory_pdf(self):
        self.ensure_one()
        if not self.env.user.has_group('stock.group_stock_user'):
            raise AccessError(_('No tiene permisos para imprimir reportes de inventario.'))
        action = self._apply_inventory_filters(super().open_at_date())
        products = self.env['product.product'].with_context(action['context']).search(
            action['domain'] + [('qty_available', '!=', 0)])
        return products.with_context(action['context']).action_pdf()
