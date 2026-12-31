# -*- coding: utf-8 -*-
import base64
import json
import time
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from ..models import catalog_local, catalog_web
from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError, ValidationError


class TestStockAnalysis(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company
        group = self.env.ref('analytics_sales.group_analytics_sales_admin')
        self.env.user.sudo().write({'groups_id': [(4, group.id)]})
        local_model = self.env['analytics.sales.local'].sudo()
        self.local_a = local_model.create({'name': 'PRUEBA STOCK LOCAL A', 'company_id': self.company.id})
        self.local_b = local_model.create({'name': 'PRUEBA STOCK LOCAL B', 'company_id': self.company.id})
        self.manager = self.env['res.users'].sudo().with_context(no_reset_password=True).create({
            'name': 'Prueba Gerente Stock', 'login': 'stock_manager_%s' % self.company.id,
            'company_id': self.company.id,
            'company_ids': [(6, 0, [self.company.id])],
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.env['analytics.sales.user.access'].create({
            'user_id': self.manager.id, 'company_id': self.company.id,
            'role': 'gerente_ventas', 'local_ids': [(6, 0, [self.local_a.id])],
        })
        self.stock = self.env['analytics.sales.stock.move']

    def _row(self, bodega, product, freq, ingresos):
        return {
            'Stock': '1.00', 'Costo': '12.000000', 'producto': product,
            'nProducto': 'Producto de prueba  ', 'Bodega': bodega[:3],
            'nBodega': bodega, 'Linea': 'NO USAR', 'nLinea': 'ACCESORIOS DE TELEFONOS',
            'Marca': 'MARCA TEST', 'Proveedor': 'PROVEEDOR PRUEBA',
            'Fecha': 'mar 10 2026 12:00:00:000', 'Dias': 293,
            'Ingresos': ingresos, 'Frecuencia': freq, 'Ventas': '777.00',
        }

    def test_dashboard_uses_server_scope_before_building_catalog(self):
        active = dict(self._row(self.local_b.name, 'SHARED', 9, '45'),
                      Bodega='T02', Proveedor='PROVEEDOR EXCLUSIVO B')
        idle = dict(self._row(self.local_a.name, 'SHARED', 0, None),
                    Bodega='T01', Fecha=None, Dias=0)
        zero = dict(self._row(self.local_a.name, 'ZERO', 2, '0.00'), Bodega='T01')
        self.stock._replace_stock_snapshot([active, idle, zero], self.company)
        report = self.env['analytics.sales.stock.report']
        admin = report.get_stock_dashboard()
        self.assertEqual(len(admin['rows']), 3)
        self.assertEqual({w[0] for w in admin['warehouses']}, {'T01', 'T02'})
        limited = report.with_user(self.manager).get_stock_dashboard()
        self.assertEqual(limited['role'], 'gerente_ventas')
        self.assertEqual(limited['company_id'], self.company.id)
        self.assertEqual(limited['warehouses'], [('T01', self.local_a.name)])
        self.assertEqual(len(limited['catalog']), 2)
        self.assertNotIn('PROVEEDOR EXCLUSIVO B', str(limited))
        data = {limited['catalog'][r[0]][0]: r for r in limited['rows']}
        self.assertEqual(data['SHARED'][2:], (1.0, None, 0, None, None, 777.0))
        self.assertEqual(data['ZERO'][2:], (1.0, 0.0, 2, '2026-03-10', 293, 777.0))

    def test_dashboard_includes_all_authorized_pages(self):
        records = [self._row(self.local_a.name, 'ITEM-%03d' % i, i, '2.00')
                   for i in range(113)]
        self.stock._replace_stock_snapshot(records, self.company)
        report = self.env['analytics.sales.stock.report'].with_user(self.manager)
        snapshot = report.get_stock_dashboard()
        self.assertEqual(len(snapshot['rows']), 113)
        self.assertEqual(len(snapshot['catalog']), 113)
        self.assertEqual(sum(row[2] for row in snapshot['rows']), 113.0)
        self.assertEqual(sum(row[3] for row in snapshot['rows']), 226.0)

    def test_stock_snapshot_and_scope(self):
        first = self._row('PRUEBA STOCK LOCAL A', 'SKU001', 4, '8.00')
        second = self._row('PRUEBA STOCK LOCAL B', 'SKU002', 14, '9.00')
        stats = self.stock._replace_stock_snapshot([first, second], self.company)
        self.assertEqual(stats['created'], 2)
        admin = self.env['analytics.sales.stock.report'].get_analysis({'line':'ACCESORIOS DE TELEFONOS'})
        self.assertEqual(admin['total'], 2)
        self.assertEqual(admin['metrics']['products'], 2)
        self.assertEqual(admin['metrics']['frequency'], 18)
        self.assertEqual(admin['rows'][0]['product_code'], 'SKU002')
        self.assertEqual(str(admin['rows'][0]['movement_date']), '2026-03-10')
        limited = self.env['analytics.sales.stock.report'].with_user(self.manager).get_analysis({})
        self.assertEqual(limited['role'], 'gerente_ventas')
        self.assertEqual({row['product_code'] for row in limited['rows']}, {'SKU001'})
        self.assertEqual(limited['metrics']['frequency'], 4)
        second['Frecuencia'] = 2
        stats = self.stock._replace_stock_snapshot([second], self.company)
        self.assertEqual(stats['removed'], 1)
        self.assertEqual(stats['updated'], 1)

    def test_movimientos_por_bodega_suma_todo_y_respeta_locales(self):
        rows = []
        for index in range(60):
            rows.append(self._row('PRUEBA STOCK LOCAL A', 'SKU-A-%03d' % index,
                                  1, '1.00'))
        rows.append(self._row('PRUEBA STOCK LOCAL B', 'SKU-B', 99, '1.00'))
        self.stock._replace_stock_snapshot(rows, self.company)
        report = self.env['analytics.sales.stock.report']
        admin = report.get_analysis({})
        self.assertEqual(admin['total'], 61)
        self.assertEqual(len(admin['rows']), 50)
        self.assertEqual(len(admin['warehouses']), 2)
        self.assertEqual(admin['warehouses'][0]['name'], 'PRUEBA STOCK LOCAL B')
        self.assertEqual(admin['warehouses'][0]['frequency'], 99)
        self.assertEqual(admin['warehouses'][1]['name'], 'PRUEBA STOCK LOCAL A')
        self.assertEqual(admin['warehouses'][1]['frequency'], 60)
        manager = report.with_user(self.manager).get_analysis({})
        self.assertEqual(manager['total'], 60)
        self.assertEqual(manager['warehouses'], [{
            'name': 'PRUEBA STOCK LOCAL A', 'code': 'PRU', 'frequency': 60,
            'stock': 60, 'income': 60,
        }])
        filtered = report.get_analysis({'warehouse': 'PRUEBA STOCK LOCAL A'})
        self.assertEqual(len(filtered['warehouses']), 1)
        self.assertEqual(filtered['warehouses'][0]['frequency'], 60)

    def test_stock_missing_income_does_not_invent_zero(self):
        base = self._row('PRUEBA STOCK LOCAL A', 'SKU-INCOME-EMPTY', 2, '')
        zero = self._row('PRUEBA STOCK LOCAL A', 'SKU-INCOME-ZERO', 3, '0.00')
        self.stock._replace_stock_snapshot([base, zero], self.company)
        report = self.env['analytics.sales.stock.report'].get_analysis({})
        rows = {row['product_code']: row for row in report['rows']}
        self.assertFalse(rows['SKU-INCOME-EMPTY']['income_reported'])
        self.assertTrue(rows['SKU-INCOME-ZERO']['income_reported'])
        self.assertEqual(report['metrics']['missing_income'], 1)
        self.assertEqual(report['metrics']['income'], 0)
        self.assertEqual(report['brands'][0]['income'], 0)
        missing = self.env['analytics.sales.stock.report'].get_analysis({'search': 'SKU-INCOME-EMPTY'})
        self.assertIsNone(missing['brands'][0]['income'])
        self.assertIsNone(missing['warehouses'][0]['income'])
        with self.assertRaisesRegex(ValidationError, 'Fila 2: Ingresos no es numérico'):
            invalid = self._row('PRUEBA STOCK LOCAL A', 'SKU-INCOME-BAD', 2, 'not a number')
            self.stock._replace_stock_snapshot([base, invalid], self.company)
        self.assertEqual(self.stock.sudo().search_count([
            ('company_id', '=', self.company.id),
            ('product_code', '=', 'SKU-INCOME-EMPTY')]), 1)

    def test_stock_json_missing_date_is_kept_without_inventing_movement(self):
        valid = self._row('PRUEBA STOCK LOCAL A', 'SKU-DATE-OK', 2, '5.00')
        no_movement = self._row('PRUEBA STOCK LOCAL A', 'SKU-DATE-EMPTY', 0, None)
        no_movement.update({'Fecha': None, 'Dias': 0, 'Frecuencia': 0, 'Stock': '2.00'})
        self.stock._replace_stock_snapshot([valid, no_movement], self.company)
        report = self.env['analytics.sales.stock.report'].get_analysis({})
        rows = {row['product_code']: row for row in report['rows']}
        self.assertEqual(report['total'], 2)
        self.assertFalse(rows['SKU-DATE-EMPTY']['movement_date'])
        self.assertEqual(rows['SKU-DATE-EMPTY']['stock_qty'], 2)
        self.assertFalse(rows['SKU-DATE-EMPTY']['income_reported'])
        self.assertEqual(report['metrics']['missing_income'], 1)
        self.assertEqual(report['missing_dates'], 1)
        self.assertEqual(report['aging'][-1], {'name': 'Sin último movimiento', 'value': 1})
        self.assertEqual(report['aging'][0]['value'], 0)
        self.assertEqual(report['metrics']['days'], 293)
        self.assertEqual(str(report['last_movement_date']), '2026-03-10')
        self.assertEqual(len(report['recent_movements']), 1)
        self.assertEqual(report['recent_movements'][0]['product_code'], 'SKU-DATE-OK')

    def test_non_empty_bad_date_still_fails_without_erasing(self):
        valid = self._row('PRUEBA STOCK LOCAL A', 'SKU-DATE-OK', 2, '5.00')
        self.stock._replace_stock_snapshot([valid], self.company)
        invalid = self._row('PRUEBA STOCK LOCAL A', 'SKU-BAD-DATE', 1, '3.00')
        invalid['Fecha'] = 'fecha inexistente'
        with self.assertRaisesRegex(ValidationError, 'Fecha inválida'):
            self.stock._replace_stock_snapshot([valid, invalid], self.company)
        self.assertEqual(self.stock.sudo().search_count([
            ('company_id', '=', self.company.id),
            ('product_code', '=', 'SKU-DATE-OK')]), 1)

    def test_oldest_movements_are_sorted_by_date_not_frequency(self):
        old_row = self._row('PRUEBA STOCK LOCAL A', 'SKU-OLD', 100, '8.00')
        old_row['Fecha'] = '2026-03-10'
        recent_row = self._row('PRUEBA STOCK LOCAL A', 'SKU-NEW', 1, '2.00')
        recent_row['Fecha'] = '2026-12-21'
        other_store_row = self._row('PRUEBA STOCK LOCAL B', 'SKU-OTHER', 1, '2.00')
        other_store_row['Fecha'] = '2026-12-28'
        self.stock._replace_stock_snapshot([old_row, recent_row, other_store_row], self.company)
        report = self.env['analytics.sales.stock.report']
        admin = report.get_analysis({})
        self.assertEqual(admin['rows'][0]['product_code'], 'SKU-OLD')
        self.assertEqual(str(admin['last_movement_date']), '2026-03-10')
        self.assertEqual([r['product_code'] for r in admin['recent_movements']], ['SKU-OLD', 'SKU-NEW', 'SKU-OTHER'])
        manager = report.with_user(self.manager).get_analysis({})
        self.assertEqual(str(manager['last_movement_date']), '2026-03-10')
        self.assertEqual([r['product_code'] for r in manager['recent_movements']], ['SKU-OLD', 'SKU-NEW'])
        self.assertNotIn('SKU-OTHER', [r['product_code'] for r in manager['recent_movements']])

    def test_oldest_chart_takes_ten_oldest_from_all_filtered_rows(self):
        rows = []
        for day in range(1, 13):
            row = self._row('PRUEBA STOCK LOCAL A', 'SKU-%02d' % day,
                            200 if day == 12 else 1, '1.00')
            row['Fecha'] = '2026-01-%02d' % day
            rows.append(row)
        undated = self._row('PRUEBA STOCK LOCAL A', 'SKU-NO-DATE', 0, None)
        undated.update({'Fecha': None, 'Dias': 0})
        rows.append(undated)
        self.stock._replace_stock_snapshot(rows, self.company)
        result = self.env['analytics.sales.stock.report'].get_analysis({})
        # El ranking por frecuencia y el de antigüedad son independientes.
        self.assertEqual(result['rows'][0]['product_code'], 'SKU-12')
        self.assertEqual(result['total'], 13)
        self.assertEqual(str(result['last_movement_date']), '2026-01-01')
        self.assertEqual([r['product_code'] for r in result['recent_movements']],
                         ['SKU-%02d' % day for day in range(1, 11)])
        self.assertNotIn('SKU-NO-DATE',
                         [r['product_code'] for r in result['recent_movements']])

    def test_reject_bad_snapshot_without_erasing(self):
        valid = self._row('PRUEBA STOCK LOCAL A', 'SKU003', 8, '1.00')
        self.stock._replace_stock_snapshot([valid], self.company)
        invalid = dict(valid, Dias='invalid')
        with self.assertRaises(ValidationError):
            self.stock._replace_stock_snapshot([invalid], self.company)
        self.assertEqual(self.stock.sudo().search_count([('company_id', '=', self.company.id),
                                                         ('product_code', '=', 'SKU003')]), 1)

    def test_all_stock_profiles_are_scoped(self):
        own = dict(self._row(self.local_a.name, 'LOCAL', 1, '7'),
                   Bodega='AAA', Ventas='6.25', nLinea='LÍNEA A')
        other = dict(self._row(self.local_b.name, 'EXTERNO', 0, None),
                     Bodega='BBB', Ventas='999', nLinea='LÍNEA B')
        self.stock._replace_stock_snapshot([own, other], self.company)
        report = self.env['analytics.sales.stock.report']
        self.assertEqual(report.get_analysis()['metrics']['sales'], 1005.25)
        profile = self.env['analytics.sales.user.access'].search([
            ('user_id', '=', self.manager.id), ('company_id', '=', self.company.id)])
        menu = self.env.ref('analytics_sales_gerente_ventas.menu_analytics_sales_stock_analysis')
        for role in ('gerente_ventas', 'supervisor', 'tienda'):
            with self.subTest(role=role):
                profile.write({'role': role})
                self.assertTrue(menu.groups_id & self.manager.groups_id)
                user_report = report.with_user(self.manager)
                snapshot = user_report.get_stock_dashboard()
                self.assertEqual(snapshot['role'], role)
                self.assertEqual(snapshot['warehouses'], [('AAA', self.local_a.name)])
                self.assertEqual([item[-1] for item in snapshot['rows']], [6.25])
                self.assertNotIn('EXTERNO', str(snapshot))
                report_data = user_report.get_analysis()
                self.assertEqual(report_data['metrics']['sales'], 6.25)
                self.assertEqual(report_data['lines'], [{'name': 'LÍNEA A', 'frequency': 1}])
                self.assertEqual(user_report.get_analysis({'warehouse': self.local_b.name})['total'], 0)
                self.assertEqual(user_report.get_analysis({}, 0, 'no_movement')['total'], 0)
                with self.assertRaises(AccessError):
                    self.stock.with_user(self.manager).search_read([], ['sales_qty'])
                if role in ('tienda', 'supervisor'):
                    with self.assertRaises(AccessError):
                        self.env['analytics.sales.sync'].with_user(self.manager).action_sync_stock_now()
        profile.unlink()
        with self.assertRaises(AccessError):
            report.with_user(self.manager).get_stock_dashboard()

    def test_supplier_not_sent_or_searchable_by_supervisor(self):
        marker = 'FABRICANTE RESERVADO 721'
        records = [dict(self._row(self.local_a.name, 'PRD-%03d' % i, 2, '3.50'),
                        Proveedor=marker if i == 0 else 'FABRICANTE ALTERNATIVO')
                   for i in range(54)]
        self.stock._replace_stock_snapshot(records, self.company)
        profile = self.env['analytics.sales.user.access'].search([
            ('user_id', '=', self.manager.id), ('company_id', '=', self.company.id)])
        profile.write({'role': 'supervisor'})
        report = self.env['analytics.sales.stock.report'].with_user(self.manager)
        data = report.get_stock_dashboard()
        self.assertFalse(data['show_supplier'])
        self.assertTrue(all(len(row) == 4 for row in data['catalog']))
        self.assertEqual(len(data['rows']), 54)
        self.assertNotIn(marker, str(data))
        result = report.get_analysis()
        self.assertNotIn('supplier', result['options'])
        self.assertNotIn(marker, str(result))
        for offset in (0, 50):
            page = report.get_analysis(offset=offset)
            self.assertTrue(page['rows'])
            self.assertTrue(all('supplier' not in row for row in page['rows']))
        self.assertEqual(report.get_analysis({'search': marker})['total'], 0)
        self.assertEqual(report.get_analysis({'search': 'PRD-000'})['total'], 1)
        for chart in (None, 'product_stock', 'product_income', 'no_movement'):
            with self.assertRaises(AccessError):
                report.get_analysis({'supplier': marker}, chart=chart)
        with self.assertRaises(AccessError):
            self.stock.with_user(self.manager).search_read([], ['supplier'])

    def test_other_stock_profiles_keep_supplier(self):
        marker = 'FABRICANTE 1842'
        self.stock._replace_stock_snapshot([
            dict(self._row(self.local_a.name, 'PRD-01', 1, '7'), Proveedor=marker)
        ], self.company)
        report = self.env['analytics.sales.stock.report']
        profile = self.env['analytics.sales.user.access'].search([
            ('user_id', '=', self.manager.id), ('company_id', '=', self.company.id)])
        for role in ('administrador', 'gerente_ventas', 'tienda'):
            with self.subTest(role=role):
                if role != 'administrador':
                    profile.write({'role': role})
                user_report = report if role == 'administrador' else report.with_user(self.manager)
                data = user_report.get_stock_dashboard()
                self.assertTrue(data['show_supplier'])
                self.assertEqual(data['catalog'][0][4], marker)
                result = user_report.get_analysis({'search': marker})
                self.assertEqual(result['total'], 1)
                self.assertIn(marker, result['options']['supplier'])
                self.assertEqual(result['rows'][0]['supplier'], marker)
                self.assertEqual(user_report.get_analysis({'supplier': marker})['total'], 1)

    def test_sales_are_usd_without_price_or_quantity_conversion(self):
        invoice_a = dict(self._row(self.local_a.name, 'DOLARES', 12, '8.00'),
                         Stock='51.00', Ventas='430735.63', Bodega='AAA')
        invoice_b = dict(self._row(self.local_b.name, 'DOLARES', 4, '9.00'),
                         Stock='6.00', Ventas='0.37', Bodega='BBB')
        self.stock._replace_stock_snapshot([invoice_a, invoice_b], self.company)
        report = self.env['analytics.sales.stock.report']
        view = report.get_stock_dashboard()
        self.assertEqual(sorted(r[-1] for r in view['rows']), [0.37, 430735.63])
        self.assertEqual(report.get_analysis()['metrics']['sales'], 430736.00)
        limited = report.with_user(self.manager).get_analysis()['metrics']
        self.assertEqual(limited['sales'], 430735.63)
        self.assertEqual(limited['stock'], 51.0)
        self.assertEqual(limited['income'], 8.0)
        self.assertEqual(limited['frequency'], 12)

    def test_sales_missing_zero_updates_and_invalid_values(self):
        first = dict(self._row(self.local_a.name, 'ONE', 4, '4'), Ventas='2.75')
        zero = dict(first, producto='ZERO', Ventas='0')
        missing = dict(first, producto='MISSING', Ventas=None)
        report = self.env['analytics.sales.stock.report']
        self.stock._replace_stock_snapshot([first, zero, missing], self.company)
        view = report.get_stock_dashboard()
        self.assertEqual({view['catalog'][row[0]][0]: row[-1] for row in view['rows']},
                         {'ONE': 2.75, 'ZERO': 0, 'MISSING': None})
        full = report.get_analysis()
        self.assertEqual(full['metrics']['missing_sales'], 1)
        self.assertEqual(full['metrics']['sales'], 2.75)
        self.assertIsNone(report.get_analysis({'search': 'MISSING'})['metrics']['sales'])
        first['Ventas'] = '1.50'
        self.assertEqual(self.stock._replace_stock_snapshot(
            [first, zero, missing], self.company)['updated'], 1)
        with self.assertRaisesRegex(ValidationError, 'Ventas no es numérico'):
            self.stock._replace_stock_snapshot([dict(first, Ventas='mal')], self.company)
        self.assertEqual(report.get_analysis()['metrics']['sales'], 1.5)
        self.assertEqual(report.get_analysis()['total'], 3)

    def test_line_movements_include_all_pages_and_filters(self):
        rows = [dict(self._row(self.local_a.name, str(i), 2, '4'), nLinea='ALFA', Ventas='1')
                for i in range(62)]
        rows.append(dict(self._row(self.local_a.name, 'LAST', 9, '45'), nLinea='BETA', Ventas='36'))
        self.stock._replace_stock_snapshot(rows, self.company)
        report = self.env['analytics.sales.stock.report'].with_user(self.manager)
        self.assertEqual(report.get_analysis()['lines'], [
            {'name': 'ALFA', 'frequency': 124}, {'name': 'BETA', 'frequency': 9}])
        self.assertEqual(report.get_analysis({'line': 'BETA'})['metrics']['sales'], 36)
        self.assertEqual(report.get_analysis({'line': 'ALFA'})['metrics']['sales'], 62)

    def test_product_charts_by_code_and_alerts_by_warehouse(self):
        a = dict(self._row(self.local_a.name, 'SKU-A', 10, '7.25'),
                 Bodega='AAA', Stock='2', Fecha='2026-12-18')
        b = dict(self._row(self.local_b.name, 'SKU-A', 0, None),
                 Bodega='BBB', Stock='25', Fecha=None, Dias=0)
        c = dict(self._row(self.local_a.name, 'SKU-B', 9, '7.50'),
                 Bodega='AAA', Stock='3', Marca='OTRA')
        d = dict(self._row(self.local_b.name, 'SKU-B', 15, '1.00'),
                 Bodega='CCC', Stock='2', Marca='OTRA')
        self.stock._replace_stock_snapshot([a, b, c, d], self.company)
        report = self.env['analytics.sales.stock.report']
        result = report.get_analysis()
        self.assertEqual({r['name']: r['stock'] for r in result['brands']},
                         {'MARCA TEST': 27, 'OTRA': 5})
        self.assertEqual({r['name']: (r['frequency'], r['income']) for r in result['brands']},
                         {'MARCA TEST': (10, 7.25), 'OTRA': (24, 8.5)})
        warehouses = {r['code']: r for r in result['warehouses']}
        self.assertEqual(len(warehouses), 3)
        self.assertEqual(warehouses['AAA']['stock'], 5)
        self.assertEqual(warehouses['AAA']['income'], 14.75)
        self.assertEqual(warehouses['AAA']['frequency'], 19)
        self.assertIsNone(warehouses['BBB']['income'])
        charts = result['charts']
        self.assertEqual([(r['product_code'], r['value']) for r in charts['product_stock']['rows']],
                         [('SKU-A', 27), ('SKU-B', 5)])
        self.assertEqual([(r['product_code'], r['value']) for r in charts['product_income']['rows']],
                         [('SKU-B', 8.5), ('SKU-A', 7.25)])
        self.assertEqual(str(charts['product_stock']['rows'][0]['movement_date']), '2026-12-18')
        self.assertEqual(set(charts), {'product_income', 'product_stock', 'no_movement'})
        self.assertEqual([r['warehouse_code'] for r in charts['no_movement']['rows']], ['BBB'])
        limited = report.with_user(self.manager)
        own = limited.get_analysis()
        self.assertEqual(own['charts']['no_movement']['total'], 0)
        self.assertEqual(own['charts']['product_stock']['rows'][0]['value'], 3)
        self.assertEqual(own['charts']['product_income']['rows'][0]['value'], 7.5)
        self.assertEqual([r['code'] for r in own['warehouses']], ['AAA'])
        for key, page in own['charts'].items():
            self.assertEqual(limited.get_analysis({}, 0, key), page)
            self.assertEqual(limited.get_analysis({'warehouse': self.local_b.name}, 0, key)['total'], 0)
        filtered = report.get_analysis({'brand': 'OTRA', 'warehouse': self.local_a.name})
        self.assertEqual(filtered['charts']['product_stock']['total'], 1)
        self.assertEqual(filtered['charts']['product_income']['rows'][0]['value'], 7.5)
        self.assertEqual(filtered['charts']['no_movement']['total'], 0)
        with self.assertRaises(ValidationError):
            limited.get_analysis({}, 0, 'unknown')

    def test_charts_all_pages_and_missing_income(self):
        rows = [self._row(self.local_a.name, 'P%03d' % i, 10, '1') for i in range(55)]
        rows.append(dict(self._row(self.local_a.name, 'Z-EMPTY', 0, None),
                         Stock='9999', Fecha=None, Dias=0))
        rows.append(dict(self._row(self.local_a.name, 'Z-ZERO', 0, '0'), Stock='0', Fecha=None, Dias=0))
        self.stock._replace_stock_snapshot(rows, self.company)
        report = self.env['analytics.sales.stock.report']
        result = report.get_analysis()
        self.assertEqual(len(result['rows']), 50)
        self.assertEqual(result['charts']['product_stock']['rows'][0]['product_code'], 'Z-EMPTY')
        self.assertEqual(result['charts']['no_movement']['total'], 1)
        self.assertEqual(result['charts']['no_movement']['rows'][0]['value'], 9999)
        for key, total in [('product_income', 56), ('product_stock', 57)]:
            first = result['charts'][key]
            self.assertTrue(first['has_more'])
            self.assertEqual(first['total'], total)
            last = report.get_analysis({}, 50, key)
            self.assertFalse(last['has_more'])
            codes = [r['product_code'] for r in first['rows'] + last['rows']]
            self.assertEqual(len(codes), total)
            self.assertEqual(len(set(codes)), total)
            if key == 'product_income':
                self.assertNotIn('Z-EMPTY', codes)
                self.assertIn('Z-ZERO', codes)
        self.assertNotIn('charts', report.get_analysis({}, 50))

    def _config_card(self, code='ABC'):
        settings = self.env['analytics.sales.settings']
        rec = settings.browse(settings.action_open_saved()['res_id'])
        rec.write({'stock_sheet_source': 'web', 'stock_web_enabled': True, 'stock_web_url': 'https://advance.example.com/',
                   'stock_image_url': False, 'stock_test_code': code})
        rows = [dict(self._row(local.name, code, 1, '25'), Bodega=wh)
                for local, wh in ((self.local_a, 'A'), (self.local_b, 'B'))]
        self.stock._replace_stock_snapshot(rows, self.company)
        return rec, rows, self.env['analytics.sales.stock.report']

    def test_web_card_once_across_warehouses_roles_reload_and_snapshot(self):
        code = '008003002XIA25128RN17LNEG'
        config, rows, report = self._config_card(code)
        slug = '/shop/008003002xia25128rn17lneg-telefono-prueba-4261'
        search = f'''<div id="products_grid"><a href="/shop/otro-50">Otro</a>
            <a href="{slug}?search={code}">Modelo</a><a href="{slug}">Foto</a></div>'''.encode()
        page = f'''<html><body><span itemprop="image" style="display:none">/imagen-grande</span>
            <img class="product-img" src="/pequena"/>
            <img class="img product_detail_img" src="/web/image/product.product/4269/image_1024/%5B{code}%5D%20movil"/>
            <div id="collapseDescription"><p>Descripción <b>de prueba</b></p>
             <script>alert(1)</script></div>
            <div id="product_specifications"><table><tr><td>RAM</td><td>4 GB</td></tr>
            <tr><td>COLOR</td><td>Negro</td></tr><tr><td>Proveedor</td><td>Secreto</td></tr>
            </table></div></body></html>'''.encode()
        photo = BytesIO()
        Image.new('RGB', (1000, 800), '#e0eaf5').save(photo, 'PNG')
        with patch.object(catalog_web, 'download', side_effect=[
            (search, 'text/html', 'https://advance.example.com/shop?search=' + code),
            (page, 'text/html', 'https://advance.example.com' + slug),
            (photo.getvalue(), 'image/png', 'https://advance.example.com/photo'),
        ]) as get:
            snapshot = report.get_stock_dashboard()
            self.assertTrue(snapshot['web_detail'])
            self.assertNotIn('advance.example.com', str(snapshot))
            self.assertNotIn('photo', str(snapshot))
            get.assert_not_called()
            result = report.with_user(self.manager).get_product_sheet(code)
            self.assertEqual(result['state'], 'ready')
            self.assertEqual(result['attributes'], [['RAM', '4 GB'], ['COLOR', 'Negro']])
            self.assertEqual(result['description'], 'Descripción de prueba')
            image = Image.open(BytesIO(base64.b64decode(result['photo'])))
            self.assertEqual((image.format, image.size), ('JPEG', (640, 512)))
            self.assertEqual(get.call_args_list[0].args[0], 'https://advance.example.com/shop?search=' + code)
            self.assertEqual(get.call_args_list[1].args[0], 'https://advance.example.com' + slug)
            self.assertIn('image_1024', get.call_args_list[2].args[0])
            rows[1]['Ventas'] = 300.15
            self.stock._replace_stock_snapshot(rows, self.company)
            self.env.invalidate_all()
            self.assertEqual(report.get_product_sheet(code), result)
            other = dict(rows[0], producto='OTRO')
            self.stock._replace_stock_snapshot([other], self.company)
            with self.assertRaises(AccessError):
                report.get_product_sheet(code)
            self.stock._replace_stock_snapshot(rows, self.company)
            self.assertEqual(report.get_product_sheet(code), result)
            self.assertEqual(get.call_count, 3)
            self.assertEqual(self.env['analytics.sales.product.sheet'].sudo().search_count([
                ('product_code', '=', code), ('company_id', '=', self.company.id)]), 1)

    def test_web_card_denies_wrong_scope_and_respects_deactivation(self):
        config, rows, report = self._config_card()
        config.stock_web_enabled = False
        with patch.object(catalog_web, 'fetch_sheet') as fetch:
            self.assertFalse(report.get_stock_dashboard()['web_detail'])
            self.assertEqual(report.get_product_sheet('ABC')['state'], 'disabled')
            config.stock_web_enabled = True
            self.stock._replace_stock_snapshot([rows[1]], self.company)
            with self.assertRaises(AccessError):
                report.with_user(self.manager).get_product_sheet('ABC')
            with self.assertRaises(AccessError):
                config.with_user(self.manager).action_test_product_sheet()
            with self.assertRaises(AccessError):
                report.get_product_sheet('OTRO')
            with self.assertRaises(ValidationError):
                report.get_product_sheet(['ABC'])
            with self.assertRaises(AccessError):
                self.env['analytics.sales.product.sheet'].with_user(self.manager).search_read([])
            fetch.assert_not_called()

    def test_web_card_missing_cooldown_manual_retry_and_preserve(self):
        config, rows, report = self._config_card()
        data = {'description': 'Ficha de control', 'photo': False, 'attributes': [['Tamaño', 'M']]}
        with patch.object(catalog_web, 'fetch_sheet', side_effect=[
                catalog_web.CatalogError('Sin coincidencia'), data, TimeoutError(), dict(data, description='Otra')]) as fetch:
            self.assertEqual(report.get_product_sheet('ABC')['state'], 'unavailable')
            self.assertEqual(report.get_product_sheet('ABC')['state'], 'unavailable')
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(config.action_test_product_sheet()['params']['type'], 'success')
            self.assertEqual(report.get_product_sheet('ABC')['description'], 'Ficha de control')
            self.assertEqual(config.action_test_product_sheet()['params']['type'], 'warning')
            self.assertEqual(report.get_product_sheet('ABC')['description'], 'Ficha de control')
            config.stock_web_url = 'https://catalogo.example.com/producto/{codigo}'
            self.assertEqual(report.get_product_sheet('ABC')['description'], 'Otra')
            self.assertEqual(fetch.call_count, 4)

    def test_web_card_source_validation_and_exact_match(self):
        config, rows, report = self._config_card()
        for url in ('file:///ruta/{codigo}', 'http://127.0.0.1/', 'https://[::1]/',
                    'https://user:password@ejemplo.com/', 'http://10.1.0.3/', 'https://{codigo}.ejemplo.com/'):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                config.stock_web_url = url
        self.assertEqual(catalog_web.render_url('https://ejemplo.com/sku/{codigo}', 'AA&B #/'),
                         'https://ejemplo.com/sku/AA%26B%20%23%2F')
        with patch.object(catalog_web.socket, 'getaddrinfo', return_value=[
                (2, 1, 6, '', ('192.168.1.2', 443))]), self.assertRaises(catalog_web.CatalogError):
            catalog_web.download('https://catalogo.example.com/', 800, time.monotonic() + 2)
        for links in (['/shop/xyz-otro-3'], ['/shop/abc-uno-1', '/shop/abc-dos-2'],
                      ['https://otro.example.com/shop/abc-otro-3']):
            data = '<div id="products_grid">' + ''.join('<a href="%s">a</a>' % url for url in links) + '</div>'
            self.assertFalse(catalog_web.shop_link(data.encode(), 'https://advance.example.com/shop', 'ABC'))
        with self.assertRaises(ValueError):
            catalog_web.parse_sheet(b'<html><img class="product_detail_img" src="/web/image/%5BXYZ%5D" /></html>',
                                    'text/html', 'ABC')

    def test_web_card_json_supplier_and_no_stale_product(self):
        config, rows, report = self._config_card()
        config.stock_web_url = 'https://catalogo.example.com/{codigo}'
        payload = {'data': [{'codigo': 'AAA', 'descripcion': 'Incorrecta'}, {
            'codigo': 'ABC', 'descripcion': '<p>Producto 1</p>',
            'atributos': [{'nombre': 'Talla', 'valor': 'M'}, {'nombre': 'Proveedor', 'valor': 'PRIVADO'}]}]}
        with patch.object(catalog_web, 'download', return_value=(json.dumps(payload).encode(), 'application/json',
                                                                'https://catalogo.example.com/ABC')):
            result = report.get_product_sheet('ABC')
        self.assertEqual(result['description'], 'Producto 1')
        self.assertEqual(result['attributes'], [['Talla', 'M']])
        self.assertNotIn('PRIVADO', str(result))
        with self.assertRaises(ValueError):
            catalog_web.parse_sheet(json.dumps(payload).encode(), 'application/json', 'ZZZ')

    def test_web_card_incomplete_temporarily_unavailable_picture(self):
        config, rows, report = self._config_card()
        partial = {'description': 'Ficha válida', 'attributes': [['Color', 'Azul']], 'photo_failed': True}
        with patch.object(catalog_web, 'fetch_sheet', side_effect=[partial, TimeoutError(), dict(
                partial, photo_failed=False, description='Ficha completa')]) as fetch:
            original = report.get_product_sheet('ABC')
            self.assertTrue(original['attributes'])
            self.assertFalse(original['photo'])
            self.assertEqual(report.get_product_sheet('ABC'), original)
            self.assertEqual(fetch.call_count, 1)
            sheet = self.env['analytics.sales.product.sheet'].sudo().search([
                ('product_code', '=', 'ABC'), ('company_id', '=', self.company.id)])
            sheet.retry_after = '2021-01-01 00:00:00'
            self.assertEqual(report.get_product_sheet('ABC'), original)
            self.assertEqual(fetch.call_count, 2)
            sheet.retry_after = '2021-01-01 00:00:00'
            self.assertEqual(report.get_product_sheet('ABC')['description'], 'Ficha completa')
            self.assertFalse(sheet.retry_after)
            self.assertEqual(fetch.call_count, 3)

    def test_web_catalog_all_codes_even_zero_no_repeat_or_test_code(self):
        config, rows, report = self._config_card('LOT-00')
        config.stock_test_code = False
        entries = [dict(row, producto='LOT-%02d' % index, Stock='0' if index == 11 else '40')
                   for row in rows for index in range(12)]
        self.stock._replace_stock_snapshot(entries, self.company)
        worker = config.sudo()
        self.assertEqual(config._catalog_counts(), {'total': 12, 'ready': 0, 'pending': 12, 'retry': 0})
        result = {'description': 'Artículo de prueba', 'photo': False, 'attributes': [['Dimensión', '12']]}
        with patch.object(catalog_web, 'fetch_sheet', return_value=result) as get:
            config.action_schedule_inventory_sheets()
            report.get_stock_dashboard()
            get.assert_not_called()
            # Una consulta interactiva adelanta el producto y el lote lo salta.
            report.with_user(self.manager).get_product_sheet('LOT-10')
            for size in [5, 5, 1, 0]:
                batch = worker._catalog_todo()
                self.assertEqual(len(batch), size)
                for code in batch:
                    self.assertEqual(worker._prepare_inventory_code(code), 'ready')
            self.assertEqual(config._catalog_counts(), {'total': 12, 'ready': 12, 'pending': 0, 'retry': 0})
            self.assertEqual({c.args[2] for c in get.call_args_list}, {'LOT-%02d' % i for i in range(12)})
            self.assertEqual(get.call_count, 12)
            self.stock._replace_stock_snapshot([dict(row, Stock='22') for row in entries], self.company)
            self.assertFalse(worker._catalog_todo())
            self.stock._replace_stock_snapshot(entries + [dict(rows[0], producto='LATER')], self.company)
            self.assertEqual(worker._catalog_todo(), ['LATER'])
            self.stock._replace_stock_snapshot(entries, self.company)
            self.assertEqual(worker._prepare_inventory_code('LATER'), 'removed')
            self.assertEqual(get.call_count, 12)

    def test_web_catalog_retry_source_and_inactive_company(self):
        config, rows, report = self._config_card('TEST-BATCH-A')
        worker = config.sudo()
        code = 'TEST-BATCH-A'
        with patch.object(catalog_web, 'fetch_sheet', side_effect=catalog_web.ProductNotFound('Sin ficha')) as get:
            self.assertEqual(worker._prepare_inventory_code(code), 'unavailable')
            self.assertFalse(worker._catalog_todo())
            self.assertEqual(config._catalog_counts()['retry'], 1)
            self.assertEqual(report.get_product_sheet(code)['state'], 'unavailable')
            self.assertEqual(get.call_count, 1)
        row = self.env['analytics.sales.product.sheet'].sudo().search([
            ('company_id', '=', self.company.id), ('product_code', '=', code)])
        row.retry_after = '2021-01-01 00:00:00'
        self.assertEqual(worker._catalog_todo(), [code])
        config.stock_web_enabled = False
        with patch.object(catalog_web, 'fetch_sheet') as get:
            self.assertFalse(worker._catalog_todo())
            self.assertEqual(worker._prepare_inventory_code(code), 'disabled')
            with self.assertRaises(AccessError):
                worker.with_user(self.manager)._cron_fill_inventory_sheets()
            with self.assertRaises(AccessError):
                config.with_user(self.manager).action_schedule_inventory_sheets()
            get.assert_not_called()

    def test_web_catalog_company_isolation_and_schedule(self):
        config, rows, report = self._config_card('MULTI-REF')
        cron = self.env.ref('analytics_sales_gerente_ventas.ir_cron_analytics_inventory_catalog')
        self.assertEqual(cron.model_id.model, 'analytics.sales.settings')
        self.assertEqual(cron.code, 'model._cron_fill_inventory_sheets()')
        company2 = self.env['res.company'].sudo().create({'name': 'Prueba catálogo de otra compañía'})
        self.stock.sudo().with_company(company2)._replace_stock_snapshot(
            [dict(rows[0], producto='OTRA-EMPRESA'), rows[0]], company2)
        self.assertEqual(config._catalog_todo(), ['MULTI-REF'])
        with patch.object(catalog_web, 'fetch_sheet', return_value={
                'description': 'Producto local', 'photo': False, 'attributes': []}) as get:
            self.assertEqual(config.sudo()._prepare_inventory_code('OTRA-EMPRESA'), 'removed')
            config.sudo()._prepare_inventory_code('MULTI-REF')
            self.assertFalse(config._catalog_todo())
            config.stock_web_url = 'https://nueva.example.com/'
            self.assertEqual(config._catalog_todo(), ['MULTI-REF'])
            self.assertEqual(get.call_count, 1)


    def test_local_sheet_uses_live_sku_without_web_or_cache(self):
        code = 'AS32_TEST%01'
        config, rows, report = self._config_card(code)
        config.write({'stock_sheet_source': 'odoo', 'stock_web_url': False})
        self.env['product.product'].create({'name': 'Otro SKU', 'default_code': 'AS32XTESTZ01'})
        photo = BytesIO()
        Image.new('RGB', (128, 96), '#cdf123').save(photo, 'PNG')
        template = self.env['product.template'].create({
            'name': 'Ejemplo Odoo', 'company_id': self.company.id,
            'description_sale': 'Texto comercial', 'image_1920': base64.b64encode(photo.getvalue()),
        })
        template.product_variant_id.default_code = code.lower()
        with patch.object(catalog_web, 'fetch_sheet') as get:
            overview = report.get_stock_dashboard()
            self.assertTrue(overview['local_sheet'])
            self.assertTrue(overview['web_detail'])
            self.assertNotIn('photo', overview)
            self.assertFalse(config._catalog_todo())
            self.assertEqual(config.sudo()._prepare_inventory_code(code), 'disabled')
            card = report.get_product_sheet(code)
            self.assertEqual(card['state'], 'ready')
            self.assertEqual(card['description'], 'Texto comercial')
            self.assertEqual(Image.open(BytesIO(base64.b64decode(card['photo']))).format, 'JPEG')
            template.description_sale = 'Texto corregido'
            self.assertEqual(report.get_product_sheet(code)['description'], 'Texto corregido')
            self.assertFalse(self.env['analytics.sales.product.sheet'].sudo().search_count([
                ('company_id', '=', self.company.id), ('product_code', '=', code)]))
            self.stock._replace_stock_snapshot([rows[1]], self.company)
            with self.assertRaises(AccessError):
                report.with_user(self.manager).get_product_sheet(code)
            config.stock_web_enabled = False
            self.assertEqual(report.get_product_sheet(code)['state'], 'disabled')
            get.assert_not_called()

    def test_local_sheet_handles_ambiguous_and_missing_skus(self):
        code = 'AS32-LOCAL-DUP'
        config, rows, report = self._config_card(code)
        config.stock_sheet_source = 'odoo'
        with patch.object(catalog_web, 'fetch_sheet') as get:
            self.assertEqual(report.get_product_sheet(code), {'state': 'not_found'})
            products = self.env['product.product'].create([
                {'name': 'Opción A', 'default_code': code, 'company_id': False, 'description_sale': 'Ficha A'},
                {'name': 'Opción B', 'default_code': code, 'company_id': self.company.id},
            ])
            self.assertEqual(report.get_product_sheet(code), {'state': 'ambiguous'})
            products[1].active = False
            self.assertEqual(report.get_product_sheet(code)['state'], 'ready')
            get.assert_not_called()

    def test_local_sheet_shows_only_the_requested_variant(self):
        code = 'AS32-LOCAL-NEGRO'
        config, rows, report = self._config_card(code)
        config.stock_sheet_source = 'odoo'
        color = self.env['product.attribute'].create({'name': 'Color local', 'create_variant': 'always'})
        values = self.env['product.attribute.value'].create([
            {'name': 'Negro', 'attribute_id': color.id},
            {'name': 'Azul', 'attribute_id': color.id},
        ])
        template = self.env['product.template'].create({
            'name': 'Producto con opciones',
            'attribute_line_ids': [(0, 0, {'attribute_id': color.id, 'value_ids': [(6, 0, values.ids)]})],
        })
        variant = template.product_variant_ids.filtered(
            lambda p: values[0] in p.product_template_attribute_value_ids.mapped('product_attribute_value_id'))
        variant.default_code = code
        card = report.get_product_sheet(code)
        self.assertEqual(card['attributes'], [['Color local', 'Negro']])

    def test_local_sheet_keeps_available_sections(self):
        code = 'AS33-LOCAL-01'
        config, rows, report = self._config_card(code)
        config.write({'stock_sheet_source': 'odoo', 'stock_web_url': False})
        image = BytesIO()
        Image.new('RGB', (90, 90), '#00a079').save(image, 'PNG')
        template = self.env['product.template'].create({
            'name': 'Producto local', 'company_id': self.company.id,
            'description_sale': 'Ficha de ventas', 'image_1920': base64.b64encode(image.getvalue()),
        })
        template.product_variant_id.default_code = code
        self.assertEqual(template.default_code, code)
        with patch.object(catalog_local._SheetReader, 'attributes', side_effect=AccessError('Atributos')):
            result = report.get_product_sheet(code)
            self.assertEqual(result['state'], 'ready')
            self.assertEqual(result['description'], 'Ficha de ventas')
            self.assertTrue(result['photo'])
            self.assertEqual(result['attributes'], [])
        with patch.object(catalog_local._SheetReader, 'photo', side_effect=AccessError('Imagen')):
            result = report.get_product_sheet(code)
            self.assertFalse(result['photo'])
            self.assertEqual(result['description'], 'Ficha de ventas')

        lookup = catalog_local._by_sku

        def template_lookup(env, model, sku):
            if model == 'product.product':
                raise AccessError('Variante')
            return lookup(env, model, sku)

        with patch.object(catalog_local, '_by_sku', side_effect=template_lookup):
            result = report.get_product_sheet(code)
            self.assertEqual(result['state'], 'ready')
            self.assertTrue(result['photo'])
            self.assertEqual(result['description'], 'Ficha de ventas')
        with patch.object(catalog_local, '_by_sku', side_effect=AccessError('Catálogo')):
            self.assertEqual(report.get_product_sheet(code), {'state': 'forbidden'})
