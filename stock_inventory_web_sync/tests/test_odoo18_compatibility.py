"""Regression checks for the Odoo 18 port (no Odoo runtime needed)."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class Odoo18Compatibility(unittest.TestCase):
    def test_views_use_list_and_modifiers(self):
        root = ET.parse(ROOT / 'views/inventory_web_views.xml')
        self.assertFalse(root.findall('.//tree'))
        self.assertEqual(len(root.findall('.//list')), 3)
        self.assertFalse(any('attrs' in node.attrib or 'states' in node.attrib for node in root.iter()))
        self.assertFalse(root.findall(".//attribute[@name='attrs']"))
        for field in root.findall(".//field[@name='view_mode']"):
            self.assertEqual(field.text, 'list,form')

    def test_product_tabs_not_loaded(self):
        root = ET.parse(ROOT / 'views/inventory_web_views.xml')
        for view_id in ('view_product_template_inventory_web', 'view_product_variant_inventory_web_history'):
            self.assertIsNone(root.find(f".//record[@id='{view_id}']"))
        self.assertIsNotNone(root.find(".//record[@id='view_api_administrator_inventory_web_sync']"))
        self.assertIsNotNone(root.find(".//menuitem[@id='menu_inventory_web_root']"))

    def test_cron_fields_and_schedule(self):
        root = ET.parse(ROOT / 'data/ir_cron.xml')
        self.assertFalse(root.findall(".//field[@name='numbercall']"))
        self.assertFalse(root.findall(".//field[@name='doall']"))
        self.assertEqual(root.find(".//field[@name='interval_number']").text, '30')
        self.assertEqual(root.find(".//field[@name='interval_type']").text, 'minutes')

    def test_storable_creation_and_stock_guard(self):
        source = (ROOT / 'models/inventory_web_sync.py').read_text()
        self.assertIn("'type': 'consu', 'is_storable': True", source)
        self.assertIn('if not product.is_storable:', source)
        self.assertNotIn("product.type != 'product'", source)
        self.assertNotIn("'type': 'product'", source)

    def test_cache_api(self):
        source = (ROOT / 'models/inventory_web_sync.py').read_text()
        self.assertIn("Quant.invalidate_model(['quantity'])", source)
        self.assertNotIn('invalidate_cache(', source)

    def test_combo_and_component_defer_to_native(self):
        source = (ROOT / 'models/sale_order_line.py').read_text()
        cls = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef))
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '_inventory_web_warehouse_price')
        ns = {}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), '<sale>', 'exec'), ns)
        for kind, combo_item in [('combo', False), ('consu', True)]:
            line = SimpleNamespace(ensure_one=lambda: None, order_id=SimpleNamespace(pricelist_id=True),
                                   product_id=SimpleNamespace(type=kind), combo_item_id=combo_item)
            self.assertEqual(ns[method.name](line), (None, None))


if __name__ == '__main__':
    unittest.main()
