from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestWebsiteMultiWarehouse(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        Warehouse = cls.env['stock.warehouse']
        cls.wh1 = Warehouse.create({'name': 'Multi stock test 1', 'code': 'MWT1',
                                    'company_id': cls.company.id})
        cls.wh2 = Warehouse.create({'name': 'Multi stock test 2', 'code': 'MWT2',
                                    'company_id': cls.company.id})
        cls.wh3 = Warehouse.create({'name': 'Multi stock test 3', 'code': 'MWT3',
                                    'company_id': cls.company.id})
        cls.site = cls.env['website'].create({
            'name': 'Multi stock website test', 'company_id': cls.company.id,
            'warehouse_id': cls.wh1.id,
            'multi_stock_warehouse_ids': [Command.set((cls.wh1 | cls.wh2).ids)],
        })
        cls.product = cls.env['product.product'].create({
            'name': 'Multi stock test product', 'type': 'consu',
            'is_storable': True, 'allow_out_of_stock_order': False,
        })
        for wh, quantity in [(cls.wh1, 15), (cls.wh2, 10), (cls.wh3, 20)]:
            cls.env['stock.quant']._update_available_quantity(
                cls.product, wh.lot_stock_id, quantity
            )

    def test_selected_warehouses_and_native_fallback(self):
        self.assertEqual(self.site._get_product_available_qty(self.product), 25)
        self.site.multi_stock_warehouse_ids = [Command.set(self.wh2.ids)]
        self.assertEqual(self.site._get_product_available_qty(self.product), 10)
        self.site.multi_stock_warehouse_ids = [Command.clear()]
        self.assertEqual(self.site._get_product_available_qty(self.product), 15)

    def test_reservations(self):
        self.env['stock.quant']._update_reserved_quantity(
            self.product, self.wh1.lot_stock_id, 3
        )
        self.assertEqual(self.site._get_product_available_qty(self.product), 22)

    def test_cart_consolidated(self):
        order = self.env['sale.order'].create({
            'partner_id': self.env.user.partner_id.id,
            'website_id': self.site.id,
            'company_id': self.company.id,
        })
        line = self.env['sale.order.line'].create({
            'order_id': order.id, 'product_id': self.product.id, 'product_uom_qty': 4,
        })
        self.assertEqual(order._get_cart_and_free_qty(self.product, line=line), (4, 25))
        allowed, _warning = order._verify_updated_quantity(line, self.product.id, 30)
        self.assertEqual(allowed, 25)
        self.assertEqual(order.warehouse_id, self.wh1)

    def test_settings_are_per_website(self):
        second = self.env['website'].create({
            'name': 'Second multi stock website test',
            'company_id': self.company.id, 'warehouse_id': self.wh3.id,
        })
        settings = self.env['res.config.settings'].create({'website_id': second.id})
        settings.website_multi_stock_warehouse_ids = [Command.set(self.wh3.ids)]
        self.assertEqual(second.multi_stock_warehouse_ids, self.wh3)
        self.assertEqual(second._get_product_available_qty(self.product), 20)
        self.assertEqual(self.site._get_product_available_qty(self.product), 25)

    def test_other_company_rejected(self):
        other_company = self.env['res.company'].create({'name': 'Multi stock other company'})
        other_wh = self.env['stock.warehouse'].sudo().search(
            [('company_id', '=', other_company.id)], limit=1
        )
        if not other_wh:
            other_wh = self.env['stock.warehouse'].sudo().create({
                'name': 'Other company multi stock', 'code': 'MWT4',
                'company_id': other_company.id,
            })
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.site.multi_stock_warehouse_ids = [Command.set(other_wh.ids)]
