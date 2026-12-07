from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _get_cart_and_free_qty(self, product, line=None):
        self.ensure_one()
        website = self.website_id
        if not website or not website._multi_stock_configured_warehouses():
            return super()._get_cart_and_free_qty(product, line=line)
        # The optional native website_sale_collect module validates pickup
        # against its chosen warehouse. Don't override this separate workflow.
        if ('carrier_id' in self._fields and self.carrier_id
                and self.carrier_id.delivery_type == 'in_store'):
            return super()._get_cart_and_free_qty(product, line=line)
        if not line and not product:
            return 0, 0
        product = product or line.product_id
        # Match the native cart calculation, including other lines of the SKU.
        cart_qty = sum(self._get_common_product_lines(line, product).mapped('product_uom_qty'))
        return cart_qty, website._multi_stock_free_qty(product)
