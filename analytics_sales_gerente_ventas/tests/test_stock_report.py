# -*- coding: utf-8 -*-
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
