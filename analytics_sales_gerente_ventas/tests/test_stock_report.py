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
        self.assertEqual(admin['rows'][0]['movement_date'], '2026-03-10')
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
        self.assertEqual(report['last_movement_date'], '2026-03-10')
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
        self.assertEqual(admin['last_movement_date'], '2026-03-10')
        self.assertEqual([r['product_code'] for r in admin['recent_movements']], ['SKU-OLD', 'SKU-NEW', 'SKU-OTHER'])
        manager = report.with_user(self.manager).get_analysis({})
        self.assertEqual(manager['last_movement_date'], '2026-03-10')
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
        self.assertEqual(result['last_movement_date'], '2026-01-01')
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

    def test_supervisor_does_not_access_stock(self):
        supervisor = self.env['res.users'].sudo().with_context(no_reset_password=True).create({
            'name': 'Prueba Supervisor Stock', 'login': 'stock_supervisor_%s' % self.company.id,
            'company_id': self.company.id,
            'company_ids': [(6, 0, [self.company.id])],
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.env['analytics.sales.user.access'].create({
            'user_id': supervisor.id, 'company_id': self.company.id,
            'role': 'supervisor', 'local_ids': [(6, 0, [self.local_a.id])],
        })
        with self.assertRaises(AccessError):
            self.env['analytics.sales.stock.report'].with_user(supervisor).get_analysis({})
        with self.assertRaises(AccessError):
            self.env['analytics.sales.sync'].with_user(supervisor).action_sync_stock_now()
