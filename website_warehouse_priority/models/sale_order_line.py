from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    wwp_warehouse_id = fields.Many2one('stock.warehouse', string='Bodega asignada web',
                                      check_company=True, copy=False, readonly=True)

    @api.depends('wwp_warehouse_id', 'route_id', 'order_id.warehouse_id',
                 'product_packaging_id', 'product_id')
    def _compute_warehouse_id(self):
        allocated = self.filtered('wwp_warehouse_id')
        super(SaleOrderLine, self - allocated)._compute_warehouse_id()
        for line in allocated:
            line.warehouse_id = line.wwp_warehouse_id

    def _prepare_procurement_values(self, group_id=False):
        values = super()._prepare_procurement_values(group_id=group_id)
        if self.wwp_warehouse_id:
            values['warehouse_id'] = self.wwp_warehouse_id
            values['route_ids'] = self.wwp_warehouse_id.delivery_route_id
        return values

    def _inventory_web_warehouse_price(self):
        # The API price was applied to the cart before payment. Splitting for
        # logistics must not reprice a customer-approved sale. For all other
        # lines return the original API behavior unchanged.
        self.ensure_one()
        if self.wwp_warehouse_id and not self.env.context.get('force_price_recomputation'):
            return None, None
        return super()._inventory_web_warehouse_price()

    @api.depends('product_id', 'product_uom', 'product_uom_qty',
                 'order_id.warehouse_id', 'order_id.pricelist_id', 'warehouse_id')
    def _compute_price_unit(self):
        lines = self if self.env.context.get('force_price_recomputation') else self.filtered(
            lambda l: not l.wwp_warehouse_id)
        super(SaleOrderLine, lines)._compute_price_unit()

    @api.depends('product_id', 'product_uom', 'product_uom_qty',
                 'order_id.warehouse_id', 'order_id.pricelist_id', 'warehouse_id')
    def _compute_discount(self):
        lines = self if self.env.context.get('force_price_recomputation') else self.filtered(
            lambda l: not l.wwp_warehouse_id)
        super(SaleOrderLine, lines)._compute_discount()
