# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError


class TestGerenteVentas(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company
        admin_group = self.env.ref('analytics_sales.group_analytics_sales_admin')
        self.env.user.sudo().write({'groups_id': [(4, admin_group.id)]})
        locals_model = self.env['analytics.sales.local'].sudo()
        self.local_one = locals_model.create({'name': 'LOCAL GERENTE 1', 'company_id': self.company.id})
        self.local_two = locals_model.create({'name': 'LOCAL GERENTE 2', 'company_id': self.company.id})
        self.manager = self.env['res.users'].sudo().with_context(no_reset_password=True).create({
            'name': 'Gerente Ventas Pruebas',
            'login': 'test_analytics_gerente_%s' % self.company.id,
            'company_id': self.company.id,
            'company_ids': [(6, 0, [self.company.id])],
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.profile = self.env['analytics.sales.user.access'].create({
            'user_id': self.manager.id,
            'company_id': self.company.id,
            'role': 'gerente_ventas',
            'local_ids': [(6, 0, [self.local_one.id])],
        })
        move = self.env['analytics.sales.move'].sudo()
        defaults = {
            'company_id': self.company.id,
            'source_kind': 'historico',
            'date': '2026-12-01',
            'seller': 'VENDEDOR',
            'seller_code': 'VEN1',
            'line_name': 'CELULARES',
            'brand': 'TEST',
            'quantity': 1,
            'cost_known': True,
        }
        move.create(dict(defaults, source_key='gerente-fa', local_id=self.local_one.id,
                         document_number='TEST-FA', document_type='FA',
                         total_net=200, total_cost=100))
        move.create(dict(defaults, source_key='gerente-dc', local_id=self.local_one.id,
                         document_number='TEST-DC', document_type='DC',
                         total_net=100, total_cost=25))
        move.create(dict(defaults, source_key='gerente-de', local_id=self.local_one.id,
                         document_number='TEST-DE', document_type='DE',
                         total_net=50, total_cost=10))
        move.create(dict(defaults, source_key='otro-local', local_id=self.local_two.id,
                         document_number='TEST-OTRO', document_type='FA',
                         total_net=9999, total_cost=1))

    def _dashboard(self, extra=None):
        filters = {'date_from': '2026-12-01', 'date_to': '2026-12-31', 'period': 'custom'}
        filters.update(extra or {})
        return (self.env['analytics.sales.dashboard'].with_user(self.manager)
                .with_company(self.company).get_dashboard(filters))

    def test_manager_profit_and_local_restriction(self):
        manager_group = self.env.ref('analytics_sales_gerente_ventas.group_analytics_sales_gerente_ventas')
        self.assertIn(manager_group, self.manager.groups_id)
        self.assertNotIn(self.env.ref('analytics_sales.group_analytics_sales_admin'), self.manager.groups_id)
        result = self._dashboard()
        self.assertEqual(result['role'], 'gerente_ventas')
        self.assertEqual({r['name'] for r in result['rankings']['stores']}, {'LOCAL GERENTE 1'})
        self.assertEqual(len(result['options']['locals']), 1)
        self.assertEqual(result['metrics']['sales'], 250)
        self.assertEqual(result['metrics']['cost'], 115)
        self.assertEqual(result['metrics']['profit'], 135)
        self.assertEqual(result['metrics']['margin'], 54)
        self.assertFalse(result['warehouse_dashboard'])
        self.assertEqual(result['rankings']['stores'][0]['profit'], 135)
        self.assertEqual(result['rankings']['brands'][0]['profit'], 135)
        with self.assertRaises(AccessError):
            self._dashboard({'local_id': self.local_two.id})

    def test_manager_cannot_change_configuration(self):
        with self.assertRaises(AccessError):
            self.env['analytics.sales.security'].with_user(self.manager).with_company(self.company).check_admin()
        with self.assertRaises(AccessError):
            self.env['analytics.sales.sync'].with_user(self.manager).with_company(self.company).action_sync_now()
        with self.assertRaises(AccessError):
            self.env['analytics.sales.settings'].with_user(self.manager).with_company(self.company).action_open_saved()
        with self.assertRaises(AccessError):
            self.env['analytics.sales.user.access'].with_user(self.manager).with_company(self.company).create({
                'user_id': self.manager.id,
                'company_id': self.company.id,
                'role': 'gerente_ventas',
                'local_ids': [(6, 0, [self.local_one.id])],
            })

    def test_manager_changes_follow_profile_assignment(self):
        self.profile.write({'local_ids': [(6, 0, [self.local_two.id])]})
        result = self._dashboard()
        self.assertEqual(result['metrics']['sales'], 9999)
        self.assertEqual(result['metrics']['cost'], 1)
        self.assertEqual(result['metrics']['profit'], 9998)
        self.profile.write({'role': 'supervisor'})
        manager_group = self.env.ref('analytics_sales_gerente_ventas.group_analytics_sales_gerente_ventas')
        self.assertNotIn(manager_group, self.manager.groups_id)
        result = self._dashboard()
        self.assertEqual(result['role'], 'supervisor')
        self.assertNotIn('profit', result['metrics'])

    def test_bidirectional_establishments_and_standalone_locals(self):
        """Establishments accelerate selection without requiring a link for every local."""
        establishment = self.env['analytics.sales.establishment'].create({
            'name': 'ESTABLECIMIENTO TEST GERENTE', 'company_id': self.company.id,
            'local_ids': [(6, 0, [self.local_one.id, self.local_two.id])],
        })
        standalone = self.env['analytics.sales.local'].create({
            'name': 'LOCAL SIN ESTABLECIMIENTO GERENTE', 'company_id': self.company.id,
        })

        # Choosing local_ids must show their establishment, without expanding
        # the permission to the establishment's other locations.
        self.profile.write({'local_ids': [(6, 0, [self.local_one.id, standalone.id])]})
        self.assertEqual(self.profile.establishment_ids.ids, establishment.ids)
        self.assertEqual(set(self.profile.local_ids.ids), {self.local_one.id, standalone.id})
        self.assertEqual(self._dashboard()['metrics']['sales'], 250)

        # Choosing the establishment is an explicit request for all its locals;
        # the standalone local remains assigned.
        self.profile.write({'establishment_ids': [(6, 0, establishment.ids)]})
        self.assertEqual(set(self.profile.local_ids.ids),
                         {self.local_one.id, self.local_two.id, standalone.id})
        self.assertEqual(self._dashboard()['metrics']['sales'], 10249)

        # Removing an establishment must not remove a standalone local.
        self.profile.write({'establishment_ids': [(5, 0, 0)]})
        self.assertFalse(self.profile.establishment_ids)
        self.assertEqual(self.profile.local_ids.ids, standalone.ids)

        # A manager can also be assigned solely to an ungrouped local.
        self.profile.write({'local_ids': [(6, 0, [standalone.id])]})
        self.assertEqual(self.profile.local_ids.ids, standalone.ids)
        self.assertFalse(self.profile.establishment_ids)

    def test_onchange_establishment_from_local_and_reverse(self):
        establishment = self.env['analytics.sales.establishment'].create({
            'name': 'ESTABLECIMIENTO ONCHANGE', 'company_id': self.company.id,
            'local_ids': [(6, 0, [self.local_one.id, self.local_two.id])],
        })
        standalone = self.env['analytics.sales.local'].create({
            'name': 'LOCAL SUELTO ONCHANGE', 'company_id': self.company.id,
        })
        form_record = self.env['analytics.sales.user.access'].new({
            'company_id': self.company.id,
            'role': 'gerente_ventas',
            'local_ids': [(6, 0, [self.local_one.id, standalone.id])],
        })
        form_record._onchange_local_ids()
        self.assertEqual(form_record.establishment_ids.ids, establishment.ids)
        self.assertEqual(set(form_record.local_ids.ids), {self.local_one.id, standalone.id})
        form_record._onchange_establishment_ids()
        # A cascade triggered by the previous local selection must not grant
        # all sibling locales without an explicit establishment selection.
        self.assertEqual(set(form_record.local_ids.ids),
                         {self.local_one.id, standalone.id})
        form_record.establishment_ids = False
        form_record._onchange_establishment_ids()
        self.assertEqual(form_record.local_ids.ids, standalone.ids)
        form_record.establishment_ids = establishment
        form_record._onchange_establishment_ids()
        self.assertEqual(set(form_record.local_ids.ids),
                         {self.local_one.id, self.local_two.id, standalone.id})

    def test_establishment_backfill_does_not_expand_locals(self):
        establishment = self.env['analytics.sales.establishment'].create({
            'name': 'ESTABLECIMIENTO BACKFILL', 'company_id': self.company.id,
            'local_ids': [(6, 0, [self.local_one.id, self.local_two.id])],
        })
        # Bypass addon synchronization to reproduce a pre-upgrade profile.
        self.env.cr.execute(
            'DELETE FROM analytics_sales_access_establishment_rel WHERE access_id = %s',
            (self.profile.id,),
        )
        self.profile.invalidate_recordset(['establishment_ids'])
        self.assertFalse(self.profile.establishment_ids)
        self.env['analytics.sales.user.access']._initialize_establishment_links()
        self.profile.invalidate_recordset(['establishment_ids'])
        self.assertEqual(self.profile.establishment_ids.ids, establishment.ids)
        self.assertEqual(self.profile.local_ids.ids, self.local_one.ids)
