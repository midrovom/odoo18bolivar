from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestWarehousePriority(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.whs = cls.env['stock.warehouse']
        for i in range(1, 5):
            cls.whs |= cls.env['stock.warehouse'].create({
                'name': 'Priority Test %s' % i, 'code': 'WP%s' % i,
                'company_id': company.id,
            })
        cls.site = cls.env['website'].create({
            'name': 'Priority Test Website', 'company_id': company.id,
            'warehouse_id': cls.whs[0].id,
        })
        cls.priority = cls.env['website.warehouse.priority']
        for wh, priority in zip(cls.whs, ['1', '2', False, False]):
            cls.priority.create({'website_id': cls.site.id, 'warehouse_id': wh.id,
                                 'priority': priority})
        cls.product = cls.env['product.product'].create({
            'name': 'Priority Test Product', 'type': 'consu', 'is_storable': True,
            'allow_out_of_stock_order': False, 'taxes_id': [Command.clear()],
        })
        for wh, qty in zip(cls.whs, [5, 4, 2, 10]):
            cls.env['stock.quant']._update_available_quantity(cls.product, wh.lot_stock_id, qty)

    def _order(self, quantities):
        return self.env['sale.order'].create({
            'partner_id': self.env.user.partner_id.id,
            'company_id': self.env.company.id, 'website_id': self.site.id,
            'order_line': [Command.create({
                'product_id': self.product.id, 'product_uom_qty': qty,
                'price_unit': 12.63, 'tax_id': [Command.clear()], 'discount': 0,
            }) for qty in quantities],
        })

    def test_priority_and_fallback(self):
        stock = self.priority.get_available_qty_for_website(self.product.id, self.site.id)
        self.assertEqual(stock, 21)
        split = self.priority.resolve_stock_split(self.product.id, self.site.id, 12)
        self.assertEqual([(wh.id, qty) for wh, qty in split],
                         [(self.whs[0].id, 5), (self.whs[1].id, 4), (self.whs[3].id, 3)])
        self.assertFalse(self.priority.resolve_stock_split(self.product.id, self.site.id, 22))

    def test_cart_and_catalog(self):
        self.assertEqual(self.site._get_product_available_qty(self.product), 21)
        self.assertIn(self.product.product_tmpl_id.id, self.site._wwp_records()._catalog_product_ids())
        order = self._order([3])
        line = order.order_line
        allowed, warning = order._verify_updated_quantity(line, self.product.id, 22)
        self.assertEqual(allowed, 21)
        self.assertTrue(warning)

    def test_duplicate_quantities(self):
        order = self._order([12, 12])
        with self.assertRaises(ValidationError):
            order._wwp_plan(order._wwp_records())
        self.assertEqual(len(order.order_line), 2)

    def test_split_confirmation_and_procurement(self):
        order = self._order([12])
        amount = order.amount_total
        original_line = order.order_line
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        self.assertTrue(original_line.exists())
        self.assertEqual(order.amount_total, amount)
        self.assertEqual(len(order.order_line), 3)
        result = {line.wwp_warehouse_id.id: line.product_uom_qty for line in order.order_line}
        self.assertEqual(result, {self.whs[0].id: 5, self.whs[1].id: 4, self.whs[3].id: 3})
        for line in order.order_line:
            self.assertEqual(line.price_unit, 12.63)
            self.assertEqual(line.warehouse_id, line.wwp_warehouse_id)
            self.assertTrue(line.move_ids)
            self.assertTrue(all(move.location_id.warehouse_id == line.wwp_warehouse_id
                                for move in line.move_ids))
