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

    def test_stock_snapshot_accepts_blank_movement_date(self):
        # getstockmov puede omitir Fecha, devolver null o una cadena vacía.
        # No se descarta la fila; el frontend muestra «—» en la columna Fecha.
        rows = []
        for idx, fecha in enumerate((None, '', '   '), 1):
            row = self._row('PRUEBA STOCK LOCAL A', 'SKU-NODATE-%s' % idx, idx, '3.00')
            row['Fecha'] = fecha
            rows.append(row)
        result = self.stock._replace_stock_snapshot(rows, self.company)
        self.assertEqual(result['created'], 3)
        records = self.stock.sudo().search([
            ('company_id', '=', self.company.id), ('product_code', 'like', 'SKU-NODATE-')])
        self.assertEqual(len(records), 3)
        self.assertTrue(all(not rec.movement_date for rec in records))
        self.assertEqual(sum(records.mapped('frequency')), 6)
        self.assertEqual(sum(records.mapped('income_qty')), 9)

    def test_stock_snapshot_blank_date_does_not_overwrite_days(self):
        row = self._row('PRUEBA STOCK LOCAL B', 'SKU-DAYS', 7, '2.00')
        row['Fecha'] = ''
        self.stock._replace_stock_snapshot([row], self.company)
        rec = self.stock.sudo().search([
            ('company_id', '=', self.company.id), ('product_code', '=', 'SKU-DAYS')], limit=1)
        self.assertFalse(rec.movement_date)
        self.assertEqual(rec.days, 293)
        row['Fecha'] = '2026-03-10'
        self.stock._replace_stock_snapshot([row], self.company)
        self.assertEqual(rec.movement_date.isoformat(), '2026-03-10')
        row['Fecha'] = ''
        self.stock._replace_stock_snapshot([row], self.company)
        self.assertFalse(rec.movement_date)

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
