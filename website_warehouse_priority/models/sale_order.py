from odoo import models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _wwp_records(self):
        self.ensure_one()
        if not self.website_id:
            return self.env['website.warehouse.priority']
        # Click & Collect uses its own selected pickup warehouse.
        if self.carrier_id and self.carrier_id.delivery_type == 'in_store':
            return self.env['website.warehouse.priority']
        return self.website_id._wwp_records()

    def _wwp_stock_lines(self):
        return self.order_line.filtered(lambda l: l.product_id.is_storable and
                                        not l.display_type and not l.is_delivery and
                                        not l.is_downpayment and l.product_uom_qty > 0)

    def _get_cart_and_free_qty(self, product, line=None):
        self.ensure_one()
        records = self._wwp_records()
        if not records:
            return super()._get_cart_and_free_qty(product, line=line)
        if not product and not line:
            return 0, 0
        product = product or line.product_id
        uom = line.product_uom if line else product.uom_id
        qty = sum(l.product_uom._compute_quantity(l.product_uom_qty, uom, round=False)
                  for l in self._get_common_product_lines(line, product))
        stock = sum(records._stock_map(product).values())
        return qty, product.uom_id._compute_quantity(stock, uom, rounding_method='DOWN')

    def _verify_updated_quantity(self, order_line, product_id, new_qty, **kwargs):
        self.ensure_one()
        product = self.env['product.product'].browse(product_id)
        if not self._wwp_records() or not product.is_storable:
            return super()._verify_updated_quantity(order_line, product_id, new_qty, **kwargs)
        cart_qty, stock = self._get_cart_and_free_qty(product, order_line)
        old = order_line.product_uom_qty if order_line else 0
        if new_qty <= old:
            return super()._verify_updated_quantity(order_line, product_id, new_qty, **kwargs)
        uom = order_line.product_uom if order_line else product.uom_id
        desired = cart_qty - old + new_qty
        if float_compare(desired, stock, precision_rounding=uom.rounding) > 0:
            allowed = max(0.0, stock - (cart_qty - old))
            warning = _('Stock insuficiente para "%(product)s". Disponible: %(qty)s.',
                        product=product.display_name, qty=stock)
            self.shop_warning = warning
            return allowed, warning
        return super()._verify_updated_quantity(order_line, product_id, new_qty, **kwargs)

    def _wwp_plan(self, records):
        """Validate the whole order before modifying any line."""
        self.ensure_one()
        lines = self._wwp_stock_lines()
        stock = records._stock_map(lines.product_id)
        plan = []
        for line in lines:
            split = records._resolve_split(line.product_id, line.product_uom_qty,
                                           line.product_uom, stock)
            if not split:
                raise ValidationError(_(
                    'No hay stock suficiente para "%(product)s" en las bodegas de "%(website)s".',
                    product=line.product_id.display_name, website=self.website_id.name))
            if len(split) > 1 and line.combo_item_id:
                raise ValidationError(_('No se puede dividir una línea de combo entre bodegas.'))
            plan.append((line, split))
        return plan

    def _check_cart_is_ready_to_be_paid(self):
        records = self._wwp_records()
        if records:
            self._wwp_plan(records)
        return super()._check_cart_is_ready_to_be_paid()

    def action_confirm(self):
        # Confirm configured orders individually so that normal stock
        # reservations are visible to the next order in the same batch.
        configured = self.filtered(lambda o: o.state in ('draft', 'sent') and o._wwp_records())
        other = self - configured
        result = True
        if other:
            result = super(SaleOrder, other).action_confirm()
        for order in configured:
            with self.env.cr.savepoint():
                order._split_lines_by_warehouse_priority(order)
                result = super(SaleOrder, order).action_confirm()
        return result

    def _split_lines_by_warehouse_priority(self, order):
        plan = order._wwp_plan(order._wwp_records())
        total = order.amount_total
        # Store all commercial values before mutating any lines. Keep original
        # line for the first warehouse, rather than deleting referenced lines.
        snapshots = [(line, split, line.price_unit, line.discount, line.tax_id.ids)
                     for line, split in plan]
        for line, split, price, discount, tax_ids in snapshots:
            if len(split) > 1:
                clone_vals = line.copy_data()[0]
                clone_vals['order_id'] = order.id
                # The copy is not a separate cart identity or option relationship.
                clone_vals.update({'virtual_id': False, 'linked_virtual_id': False,
                                   'linked_line_id': line.linked_line_id.id})
            for index, (wh, qty) in enumerate(split):
                vals = {
                    'product_uom_qty': qty, 'wwp_warehouse_id': wh.id,
                    'route_id': wh.delivery_route_id.id,
                    'price_unit': price, 'discount': discount,
                    'tax_id': [(6, 0, tax_ids)],
                }
                if index == 0:
                    line.with_context(bypass_stock_check=True).write(vals)
                else:
                    self.env['sale.order.line'].with_context(bypass_stock_check=True).create(
                        dict(clone_vals, **vals))
        # Do not silently change the paid total due to per-line tax rounding or
        # another module. A savepoint/transaction rollback preserves the order.
        if order.currency_id.compare_amounts(order.amount_total, total):
            raise UserError(_(
                'El reparto por bodegas modificaría el total del pedido. '
                'Revise el redondeo de impuestos antes de confirmar.'))
