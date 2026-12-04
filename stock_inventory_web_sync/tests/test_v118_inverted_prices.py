"""Regression tests for inverted destinations, using the actual model methods."""
import ast
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
import unittest
from test_v117_existing_pricelist import method, Items

ROOT = Path(__file__).resolve().parents[1]


class InvertedPriceTests(unittest.TestCase):
    def setUp(self):
        self.company = SimpleNamespace(id=1)
        self.pricelist = SimpleNamespace(id=7, company_id=self.company, display_name='Configured')
        self.api = SimpleNamespace(id=23, price_list_id=self.pricelist)
        self.items = Items()
        self.service = SimpleNamespace(env={'product.pricelist.item': self.items})
        self.route = method('_price_list_destination')
        self.sync = method('_sync_price', {'float_compare': lambda a, b, precision_digits: (a > b) - (a < b)})
        self.tmpl = SimpleNamespace(id=18, list_price=99)
        self.tmpl.write = lambda vals: self.tmpl.__dict__.update(vals)

    def apply(self, prices):
        for field_id, value in prices.items():
            self.sync(self.service, self.tmpl, self.route(self.service, self.api, field_id), value, self.company)

    def test_both_prices(self):
        self.apply({1: 25.31, 2: 20.50})
        self.assertEqual(self.tmpl.list_price, 20.50)
        self.assertEqual(self.items.created[0]['fixed_price'], 25.31)
        self.assertEqual(self.items.created[0]['pricelist_id'], 7)

    def test_price2_zero_is_written_to_product(self):
        self.apply({1: 25.31, 2: 0})
        self.assertEqual(self.tmpl.list_price, 0)
        self.assertEqual(self.items.created[0]['fixed_price'], 25.31)

    def test_only_price1_does_not_overwrite_existing_sale_price(self):
        self.apply({1: 25.31})
        self.assertEqual(self.tmpl.list_price, 99)
        self.assertEqual(self.items.created[0]['fixed_price'], 25.31)

    def test_only_price2_does_not_create_pricelist_rule(self):
        self.apply({2: 20.50})
        self.assertEqual(self.tmpl.list_price, 20.50)
        self.assertFalse(self.items.created)

    def test_new_product_uses_price2(self):
        tree = ast.parse((ROOT / 'models/inventory_web_sync.py').read_text())
        values = [node for node in ast.walk(tree) if isinstance(node, ast.Dict)
                  and any(isinstance(key, ast.Constant) and key.value == 'default_code' for key in node.keys)]
        creation = next(node for node in values if any(isinstance(key, ast.Constant) and key.value == 'list_price' for key in node.keys))
        field = next(value for key, value in zip(creation.keys, creation.values) if isinstance(key, ast.Constant) and key.value == 'list_price')
        result = eval(compile(ast.Expression(field), '<creation-price>', 'eval'), {'values': {'inventory_web_price_1': 25.31, 'inventory_web_price_2': 20.50}})
        self.assertEqual(result, 20.50)

    def test_preload_uses_configured_price1_destination(self):
        calls = []
        class FakeItems(Items):
            def search(self, domain):
                calls.append(domain)
                return []
            def browse(self, ids): return ids
        self.service.env['product.pricelist.item'] = FakeItems()
        self.service._price_list_destination = lambda api, field: self.route(self.service, api, field)
        preload = method('_preload_multi_price_rules', {'defaultdict': defaultdict})
        result = preload(self.service, {'ABC': [SimpleNamespace(product_tmpl_id=self.tmpl)]}, {23: self.api}, self.company)
        self.assertIn(('pricelist_id', 'in', [7]), calls[0])
        self.assertEqual(result, {23: {18: []}})
