import math

from odoo import http, _
from odoo.http import request
from odoo.exceptions import ValidationError
from odoo.addons.website_sale.controllers.main import WebsiteSale


class WebsiteSaleWarehouseFilter(WebsiteSale):

    @http.route()
    def shop_checkout(self, try_skip_step=None, **query_params):
        order = request.website.sale_get_order()
        if order and order._wwp_records():
            try:
                order._wwp_plan(order._wwp_records())
            except ValidationError as exc:
                order.shop_warning = str(exc)
                return request.redirect('/shop/cart')
        return super().shop_checkout(try_skip_step=try_skip_step, **query_params)

    @http.route('/shop/cart/validate_stock', type='json', auth='public',
                website=True, sitemap=False)
    def cart_validate_stock(self, product_id, add_qty=1, **kwargs):
        try:
            product_id = int(product_id)
            add_qty = float(add_qty or 0)
            if not math.isfinite(add_qty):
                raise ValueError("Non-finite quantity")
        except (TypeError, ValueError, OverflowError):
            return {'warning': _('Producto o cantidad inválidos.'), 'available_qty': 0}
        website = request.website
        records = website._wwp_records()
        if not records:
            return {'warning': False, 'available_qty': None}
        product = request.env['product.product'].sudo().browse(product_id).exists()
        if (not product or not product.active or not product.sale_ok
                or not product.website_published
                or (product.website_id and product.website_id != website)
                or (product.company_id and product.company_id != website.company_id)):
            return {'warning': _('Producto no disponible.'), 'available_qty': 0}
        stock = sum(records._stock_map(product).values())
        order = website.sale_get_order()
        qty = 0.0
        if order:
            qty = sum(l.product_uom._compute_quantity(l.product_uom_qty, product.uom_id,
                                                       round=False)
                      for l in order._get_common_product_lines(product=product))
        warning = False
        if stock <= 0:
            warning = _('Lo sentimos, "%s" no tiene stock disponible.') % product.display_name
        elif add_qty > 0 and qty + add_qty > stock:
            warning = _('Solo puedes agregar %s unidades más de "%s".') % (
                max(stock - qty, 0), product.display_name)
        return {'warning': warning, 'available_qty': stock}
