# -*- coding: utf-8 -*-
from collections import defaultdict
from datetime import date, timedelta

from odoo import api, models, _
from odoo.exceptions import AccessError
from odoo.addons.analytics_sales.models.dashboard import _numbers, _feed, _pack


_COST_KEYS = ('cost', 'profit', 'margin', 'cost_complete', 'missing_cost_lines')


def _add_cost_fields(target, bucket):
    costs = _pack(bucket, True)
    target.update({key: costs[key] for key in _COST_KEYS})


def _choice_match(row, filters):
    for query_key, field_name, unknown in (
        ('line', 'line_name', 'SIN LÍNEA'),
        ('brand', 'brand', 'SIN MARCA'),
        ('seller', 'seller', 'NO IDENTIFICADO'),
    ):
        chosen = filters.get(query_key)
        if chosen and chosen != 'all' and (row.get(field_name) or unknown) != chosen:
            return False
    return True


class AnalyticsSalesDashboard(models.AbstractModel):
    _inherit = 'analytics.sales.dashboard'

    @api.model
    def get_dashboard(self, filters=None):
        role, assigned_local_ids = self.env['analytics.sales.security'].get_role_and_scope()
        result = super().get_dashboard(filters)
        if role != 'gerente_ventas':
            return result
        if not assigned_local_ids:
            raise AccessError(_('El Gerente de ventas no tiene locales autorizados.'))
        self._add_manager_profitability(result, filters if isinstance(filters, dict) else {}, assigned_local_ids)
        return result

    def _add_manager_profitability(self, result, filters, assigned_local_ids):
        company = self.env.company
        permitted = set(assigned_local_ids)
        option_locals = {loc['id'] for loc in result['options']['locals']}
        permitted &= option_locals
        # Never trust a client-provided list of stores; the company profile is
        # the only authorization source for both sales and cost information.
        if not permitted:
            raise AccessError(_('No tiene locales autorizados en esta compañía.'))

        establishment_id = result.get('selected_establishment_id') or False
        local_id = result.get('selected_local_id') or False
        establishment_options = result['options'].get('establishments', [])
        if establishment_id:
            active = next((est for est in establishment_options if est['id'] == establishment_id), None)
            if not active:
                raise AccessError(_('Establecimiento no autorizado.'))
            permitted &= set(active['local_ids'])
        if local_id:
            if local_id not in permitted:
                raise AccessError(_('Local no autorizado.'))
            primary_ids = {local_id}
        else:
            primary_ids = permitted

        move_model = self.env['analytics.sales.move'].sudo()
        source = result['source']
        scope_lines = result['presentation'].get('scope_lines', []) if result.get('scope') == 'configured' else []
        base_domain = [
            ('company_id', '=', company.id),
            ('source_kind', '=', source),
            ('document_type', 'in', ['FA', 'DC', 'DE']),
        ]
        if scope_lines:
            scope_domain = [('line_name', 'in', scope_lines)]
            if 'SIN LÍNEA' in scope_lines:
                scope_domain = ['|', ('line_name', '=', False)] + scope_domain
            base_domain += scope_domain

        data_fields = [
            'document_type', 'document_number', 'date', 'local_id',
            'seller', 'seller_code', 'line_name', 'brand', 'sku', 'product_name',
            'modelo', 'sale_type', 'quantity', 'total_net', 'total_cost', 'cost_known',
        ]

        def query(locals_ids, from_date, to_date):
            if not locals_ids:
                return []
            domain = list(base_domain) + [
                ('local_id', 'in', sorted(locals_ids)),
                ('date', '>=', from_date), ('date', '<=', to_date),
            ]
            return [row for row in move_model.search_read(domain, data_fields, order='date,id')
                    if _choice_match(row, filters)]

        primary_rows = query(primary_ids, result['date_from'], result['date_to'])
        overall = _numbers()
        dimensional = {name: defaultdict(_numbers)
                       for name in ('stores', 'lines', 'brands', 'sellers', 'products', 'models')}
        by_month = defaultdict(_numbers)
        for row in primary_rows:
            _feed(overall, row, True)
            keys = {
                'stores': str(row['local_id'][1]),
                'lines': row['line_name'] or 'SIN LÍNEA',
                'brands': row['brand'] or 'SIN MARCA',
                'sellers': row['seller'] or 'NO IDENTIFICADO',
                'products': row['sku'] or 'SIN SKU',
                'models': str(row.get('modelo') or '').strip() or 'Sin modelo',
            }
            for group, key in keys.items():
                _feed(dimensional[group][key], row, True)
            _feed(by_month[str(row['date'])[:7]], row, True)

        _add_cost_fields(result['metrics'], overall)
        for group, buckets in dimensional.items():
            for entry in result['rankings'][group]:
                key = entry.get('sku') if group == 'products' else entry['name']
                if key in buckets:
                    _add_cost_fields(entry, buckets[key])
        for month in result['trend']:
            if month['month'] in by_month:
                _add_cost_fields(month, by_month[month['month']])

        # Base comparison may intentionally ignore the selected nlocal when
        # showing the full establishment. Reproduce its authorized period and
        # grouping; never reuse a broader dataset to calculate costs.
        show_selected_local = bool(establishment_id and local_id)
        comparison_rows = primary_rows
        comparison_ids = permitted
        if local_id and not show_selected_local:
            start, end = result['date_from'], result['date_to']
            if str(filters.get('period') or 'custom').lower() in ('30', '90', 'year'):
                latest = move_model.search(list(base_domain) + [('local_id', 'in', sorted(comparison_ids))],
                                           order='date desc,id desc', limit=1)
                if latest:
                    last = latest.date
                    period = str(filters['period']).lower()
                    begin = last.replace(month=1, day=1) if period == 'year' \
                        else last - timedelta(days=int(period) - 1)
                    start, end = begin.isoformat(), last.isoformat()
            comparison_rows = query(comparison_ids, start, end)

        local_to_est = {}
        for est in establishment_options:
            for store_id in est['local_ids']:
                if store_id in comparison_ids:
                    local_to_est[store_id] = est['id']
        comp_buckets = defaultdict(_numbers)
        for row in comparison_rows:
            store_id = row['local_id'][0]
            key = establishment_id if show_selected_local else local_to_est.get(store_id)
            _feed(comp_buckets[key], row, True)
        for entry in result.get('establishment_comparison', []):
            key = entry.get('establishment_id') or None
            if key in comp_buckets:
                _add_cost_fields(entry, comp_buckets[key])
            else:
                _add_cost_fields(entry, _numbers())

        # Recalculate only commercial insights that require costs, using the
        # exact same aggregation helper as Analytics Sales itself.
        result['insights'] = self._insights(result['rankings'], result['metrics'], True)
        # Warehouse totals from the base administrator role are company-wide.
        # Sales managers must never receive those unscoped aggregates.
        result['warehouse_dashboard'] = False
