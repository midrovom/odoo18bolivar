# -*- coding: utf-8 -*-
"""Movimientos de stock y API getstockmov con aislamiento por compañía/local."""
import logging

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from .stock_parser import prepare_stock_rows

_logger = logging.getLogger(__name__)

_PRODUCT_CHARTS = ('product_income', 'product_stock', 'no_movement')
_CHART_LIMIT = 50


class AnalyticsStockMove(models.Model):
    _name = 'analytics.sales.stock.move'
    _description = 'Análisis de stock / getstockmov'
    _order = 'frequency desc, income_qty desc, id'

    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    warehouse_code = fields.Char(string='Bodega', required=True, index=True, readonly=True)
    warehouse_name = fields.Char(string='nBodega', required=True, index=True, readonly=True)
    warehouse_name_key = fields.Char(index=True, readonly=True)
    product_code = fields.Char(string='producto', required=True, index=True, readonly=True)
    product_name = fields.Char(string='nProducto', required=True, readonly=True)
    line_name = fields.Char(string='nLinea', index=True, readonly=True)
    brand = fields.Char(string='Marca', index=True, readonly=True)
    supplier = fields.Char(string='Proveedor', index=True, readonly=True)
    # Si getstockmov devuelve Fecha=null, no existe fecha del último movimiento
    # informada. Se conserva el producto sin inventar ese dato.
    movement_date = fields.Date(string='Fecha (último movimiento)', readonly=True)
    days = fields.Integer(string='Dias', readonly=True)
    stock_qty = fields.Float(string='Stock', digits=(20, 2), readonly=True)
    income_qty = fields.Float(string='Ingresos', digits=(20, 2), readonly=True)
    # Permite distinguir un cero REAL de una cantidad ausente en getstockmov.
    # El indicador solo suma cantidades efectivamente informadas.
    income_reported = fields.Boolean(string='Ingresos informados', default=True, readonly=True)
    # Conservar el nombre técnico para reutilizar los importes ya sincronizados.
    sales_qty = fields.Float(
        string='Ventas (USD)', digits=(20, 2), readonly=True,
        help='Importe en dólares estadounidenses informado por getstockmov para el producto y la bodega.')
    # Las filas previas a 18.0.1.0.25 no tienen ventas hasta su primera sincronización.
    sales_reported = fields.Boolean(string='Ventas informadas', default=False, readonly=True)
    frequency = fields.Integer(string='Frecuencia', readonly=True)
    updated_at = fields.Datetime(readonly=True)

    _sql_constraints = [
        ('stock_move_company_bodega_producto_unique',
         'unique(company_id, warehouse_code, product_code)',
         'El producto ya existe en esta bodega para la compañía.'),
    ]

    @api.model
    def _replace_stock_snapshot(self, rows, company):
        try:
            mapped = prepare_stock_rows(rows)
        except ValueError as error:
            raise ValidationError(str(error)) from error
        stock = self.sudo().with_company(company)
        existing_records = stock.search([('company_id', '=', company.id)])
        existing = {(rec.warehouse_code, rec.product_code): rec for rec in existing_records}
        now = fields.Datetime.now()
        inserts = []
        updated = 0
        for key, vals in mapped.items():
            # Odoo devuelve date. Comparar con la fecha normalizada evita
            # reescribir filas sin cambios durante cada sincronización.
            if vals['movement_date']:
                vals['movement_date'] = fields.Date.to_date(vals['movement_date'])
            rec = existing.pop(key, False)
            if rec:
                changes = {field: value for field, value in vals.items()
                           if rec[field] != value}
                if changes:
                    rec.write(dict(changes, updated_at=now))
                    updated += 1
            else:
                inserts.append(dict(vals, company_id=company.id, updated_at=now))
        for start in range(0, len(inserts), 500):
            stock.create(inserts[start:start + 500])
        if existing:
            stock.browse([rec.id for rec in existing.values()]).unlink()
        return {'rows': len(rows), 'created': len(inserts), 'updated': updated,
                'removed': len(existing), 'refreshed': len(mapped)}


class AnalyticsStockSyncLog(models.Model):
    _inherit = 'analytics.sales.sync.log'
    api_kind = fields.Selection(selection_add=[('stock', 'Análisis de stock (getstockmov)')],
                                ondelete={'stock': 'set null'})


class AnalyticsStockSync(models.AbstractModel):
    _inherit = 'analytics.sales.sync'

    @api.model
    def _stock_api_binding(self, company):
        # La versión 18.0.1.1.94 del módulo base resuelve el vínculo guardado.
        # Versiones anteriores almacenan la selección en ir.config_parameter.
        if hasattr(self, '_saved_binding'):
            return self._saved_binding(company, 'stock_api_id', 'api_stock_id')
        return self.env['ir.config_parameter'].sudo().get_param(
            'analytics_sales.api_stock_id.%s' % company.id, None)

    @api.model
    def _configured_stock_api(self, company, raise_missing=True):
        saved = self._stock_api_binding(company)
        if saved and saved != '0':
            try:
                return self._api_record_by_id(company, saved)
            except UserError:
                if raise_missing:
                    raise
                return False
        if raise_missing:
            raise UserError(_('Seleccione getstockmov en Analytics Sales → Administración → Configuración API.'))
        return False

    @api.model
    def _run_stock(self, company):
        self.env.cr.execute('SELECT pg_advisory_xact_lock(%s, %s)', (171709, company.id))
        log = self.env['analytics.sales.sync.log'].sudo().create({
            'company_id': company.id, 'origin': 'api', 'state': 'running', 'api_kind': 'stock',
        })
        endpoint, record_id = '', 0
        try:
            with self.env.cr.savepoint():
                selected = self._configured_stock_api(company)
                endpoint, record_id = self._api_identifier(selected), selected.id
                rows = self._fetch_api(company, endpoint, selected_record=selected)
                result = self.env['analytics.sales.stock.move']._replace_stock_snapshot(rows, company)
        except Exception as error:
            message = str(error)[:850]
            log.write({'ended_at': fields.Datetime.now(), 'state': 'error',
                       'api_endpoint': endpoint, 'api_config_id': record_id, 'message': message})
            _logger.exception('Analytics Sales: error en getstockmov de empresa %s', company.id)
            return {'error': message, 'rows': 0, 'created': 0, 'updated': 0,
                    'removed': 0, 'refreshed': 0}
        log.write({'ended_at': fields.Datetime.now(), 'state': 'ok',
                   'api_endpoint': endpoint, 'api_config_id': record_id,
                   'total_rows': result['rows'], 'created_rows': result['created'],
                   'updated_rows': result['updated'], 'removed_rows': result['removed'],
                   'refreshed_rows': result['refreshed'],
                   'message': _('Instantánea de getstockmov actualizada correctamente.')})
        return result

    @api.model
    def action_sync_stock_now(self):
        role, scope = self.env['analytics.sales.security'].get_role_and_scope()
        if role not in ('administrador', 'gerente_ventas') or (role == 'gerente_ventas' and not scope):
            raise AccessError(_('Solo el administrador o el gerente de ventas puede actualizar stock.'))
        result = self.sudo().with_company(self.env.company)._run_stock(self.env.company)
        if result.get('error'):
            if role == 'administrador':
                return result
            return {'error': _('No se pudo actualizar stock. Consulte al administrador.'), 'rows': 0}
        if role != 'administrador':
            return {'ok': True}
        return result

    @api.model
    def action_sync_now(self):
        # La autorización original se mantiene: supervisor/tienda pueden refrescar,
        # pero siguen sin recibir datos globales de stock ni del ERP.
        company = self.env.company
        role, _scope = self.env['analytics.sales.security'].get_role_and_scope()
        result = super().action_sync_now()
        if self._stock_api_binding(company) in (None, False, '', '0'):
            return result
        stock_result = self.sudo().with_company(company)._run_stock(company)
        if role == 'administrador':
            result['stock'] = stock_result
            if stock_result.get('error'):
                result['error'] = ' | '.join(filter(None, [result.get('error'),
                                                    'getstockmov: ' + stock_result['error']]))
        elif stock_result.get('error'):
            result['ok'] = False
        return result

    @api.model
    def cron_sync_stock(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Solo el cron técnico puede actualizar stock.'))
        for company in self.env['res.company'].sudo().search([]):
            if self._stock_api_binding(company) in (None, False, '', '0'):
                continue
            try:
                with self.env.cr.savepoint():
                    self.sudo().with_company(company)._run_stock(company)
            except Exception:
                _logger.exception('Fallo del cron getstockmov, compañía %s', company.id)
        return True


class AnalyticsStockReport(models.AbstractModel):
    _name = 'analytics.sales.stock.report'
    _description = 'Dashboard de análisis de stock'

    @api.model
    def _scope_domain(self):
        role, local_ids = self.env['analytics.sales.security'].get_role_and_scope()
        if role not in ('administrador', 'gerente_ventas', 'supervisor', 'tienda'):
            raise AccessError(_('El perfil no puede acceder al Análisis de stock.'))
        company = self.env.company
        domain = [('company_id', '=', company.id)]
        if role == 'administrador':
            return role, domain
        if not local_ids:
            raise AccessError(_('El perfil no tiene locales autorizados.'))
        assigned = self.env['analytics.sales.local'].sudo().search([
            ('company_id', '=', company.id), ('id', 'in', local_ids)])
        if set(assigned.ids) != set(local_ids):
            raise AccessError(_('El perfil contiene locales ajenos a la compañía activa.'))
        # Relación estricta por nBodega == nlocal. No se infiere acceso desde
        # una bodega de un establecimiento cuando solo se asignó 1 de sus locales.
        names = {' '.join(local.name.upper().split()) for local in assigned if local.name}
        # También se admite una bodega vinculada a un establecimiento cuando TODOS
        # sus locales están autorizados, evitando exponer otras tiendas del grupo.
        allowed_warehouses = []
        known = self.env['analytics.sales.warehouse'].sudo().search([
            ('company_id', '=', company.id), ('establishment_id', '!=', False)])
        local_set = set(local_ids)
        for warehouse in known:
            est_locals = set(warehouse.establishment_id.local_ids.ids)
            if est_locals and est_locals.issubset(local_set):
                allowed_warehouses.append(warehouse.code)
        if names and allowed_warehouses:
            domain += ['|', ('warehouse_name_key', 'in', sorted(names)),
                       ('warehouse_code', 'in', allowed_warehouses)]
        elif names:
            domain.append(('warehouse_name_key', 'in', sorted(names)))
        elif allowed_warehouses:
            domain.append(('warehouse_code', 'in', allowed_warehouses))
        else:
            domain.append(('id', '=', 0))
        return role, domain

    @api.model
    def get_stock_dashboard(self):
        """Return only the active company's authorized inventory in a single snapshot."""
        role, domain = self._scope_domain()
        company = self.env.company
        stock = self.env['analytics.sales.stock.move'].sudo().with_company(company)
        # No se debe entregar el proveedor al navegador del supervisor.
        show_supplier = role != 'supervisor'
        columns = [
            'product_code', 'product_name', 'line_name', 'brand',
            'warehouse_code', 'warehouse_name', 'stock_qty', 'income_qty',
            'income_reported', 'frequency', 'movement_date', 'days', 'sales_qty', 'sales_reported',
        ]
        if show_supplier:
            columns.append('supplier')
        rows = stock.search_read(domain, columns, order='id asc')
        catalog = {}
        warehouses = {}
        entries = []
        for row in rows:
            product = (
                row['product_code'], row['product_name'] or row['product_code'],
                row['line_name'] or 'SIN LÍNEA', row['brand'] or 'SIN MARCA',
            )
            if show_supplier:
                product += (row['supplier'] or 'SIN PROVEEDOR',)
            warehouse = row['warehouse_code']
            if warehouse not in warehouses:
                warehouses[warehouse] = (len(warehouses), row['warehouse_name'] or warehouse)
            movement = row['movement_date']
            entries.append((
                catalog.setdefault(product, len(catalog)), warehouses[warehouse][0],
                row['stock_qty'], row['income_qty'] if row['income_reported'] else None,
                row['frequency'], str(movement) if movement else None,
                row['days'] if movement else None,
                row['sales_qty'] if row['sales_reported'] else None,
            ))
        latest = self.env['analytics.sales.sync.log'].sudo().search([
            ('company_id', '=', company.id), ('origin', '=', 'api'),
            ('api_kind', '=', 'stock'), ('state', '=', 'ok'),
        ], order='ended_at desc, id desc', limit=1)
        return {
            'company_id': company.id,
            'company': company.name,
            'logo_url': ('/web/image?model=res.company&id=%s&field=logo' % company.id)
                        if company.logo else False,
            'role': role,
            'show_supplier': show_supplier,
            'updated_at': fields.Datetime.to_string(latest.ended_at) if latest else False,
            'catalog': list(catalog),
            'warehouses': [(code, item[1]) for code, item in warehouses.items()],
            'rows': entries,
        }

    @api.model
    def _product_chart(self, stock, domain, chart, offset=0):
        if chart in ('product_stock', 'product_income'):
            if chart == 'product_income':
                domain = domain + [('income_reported', '=', True)]
                measure = 'income_qty:sum'
            else:
                measure = 'stock_qty:sum'
            total = stock._read_group(domain, aggregates=['product_code:count_distinct'])[0][0]
            groups = stock._read_group(
                domain, groupby=['product_code'],
                aggregates=['product_name:max', measure, 'movement_date:max'],
                order=measure + ' desc, product_code asc', limit=_CHART_LIMIT, offset=offset,
            )
            rows = [
                {'product_code': code, 'product_name': name or code,
                 'value': quantity, 'movement_date': date}
                for code, name, quantity, date in groups
            ]
        else:
            domain = domain + [('stock_qty', '>', 0), ('frequency', '=', 0)]
            order = 'stock_qty desc, product_code asc, warehouse_code asc'
            total = stock.search_count(domain)
            rows = stock.search_read(
                domain, ['product_code', 'product_name', 'warehouse_code', 'warehouse_name',
                         'stock_qty', 'frequency', 'movement_date'],
                limit=_CHART_LIMIT, offset=offset, order=order,
            )
            for row in rows:
                row['value'] = row['stock_qty']
        return {'rows': rows, 'total': total, 'has_more': offset + len(rows) < total}

    @api.model
    def get_analysis(self, filters=None, offset=0, chart=None):
        filters = filters if isinstance(filters, dict) else {}
        try:
            offset = int(offset)
        except (TypeError, ValueError):
            offset = 0
        if offset < 0 or offset > 1000000:
            raise ValidationError(_('Paginación inválida.'))
        role, domain = self._scope_domain()
        scope_domain = list(domain)
        # Nunca se permite que el cliente cambie el alcance de la compañía.
        mapping = {'warehouse': 'warehouse_name', 'line': 'line_name', 'brand': 'brand'}
        show_supplier = role != 'supervisor'
        if show_supplier:
            mapping['supplier'] = 'supplier'
        elif filters.get('supplier'):
            raise AccessError(_('Este filtro no está disponible para su perfil.'))
        for key, field in mapping.items():
            value = str(filters.get(key) or '').strip()
            if value:
                domain.append((field, '=', value[:256]))
        query = str(filters.get('search') or '').strip()
        if query:
            if len(query) > 256:
                raise ValidationError(_('Búsqueda demasiado larga.'))
            search_fields = ['product_code', 'product_name']
            if show_supplier:
                search_fields.append('supplier')
            domain += ['|'] * (len(search_fields) - 1)
            domain += [(field, 'ilike', query) for field in search_fields]
        stock = self.env['analytics.sales.stock.move'].sudo().with_company(self.env.company)
        if chart is not None:
            if chart not in _PRODUCT_CHARTS:
                raise ValidationError(_('Gráfico de stock inválido.'))
            return self._product_chart(stock, domain, chart, offset)
        total = stock.search_count(domain)
        fields_list = ['id', 'product_code', 'product_name', 'warehouse_code', 'warehouse_name',
                       'line_name', 'brand', 'movement_date',
                       'days', 'stock_qty', 'income_qty', 'income_reported', 'frequency',
                       'sales_qty', 'sales_reported']
        if show_supplier:
            fields_list.append('supplier')
        paged = stock.search_read(domain, fields_list, limit=50, offset=offset,
                                  order='frequency desc, income_qty desc, id asc')
        result = {
            'role': role, 'rows': paged, 'offset': offset, 'total': total,
            'has_more': offset + len(paged) < total,
            'company': self.env.company.name,
            'logo_url': ('/web/image?model=res.company&id=%s&field=logo' % self.env.company.id)
                        if self.env.company.logo else False,
            'updated_at': False,
        }
        if offset:
            return result
        latest = self.env['analytics.sales.sync.log'].sudo().search([
            ('company_id', '=', self.env.company.id), ('origin', '=', 'api'),
            ('api_kind', '=', 'stock'), ('state', '=', 'ok'),
        ], order='ended_at desc,id desc', limit=1)
        result['updated_at'] = fields.Datetime.to_string(latest.ended_at) if latest else False
        # Métricas agregadas de todos los resultados filtrados, no solo del Top 50.
        group = stock.read_group(domain, ['stock_qty:sum', 'income_qty:sum',
                                          'frequency:sum', 'sales_qty:sum', 'sales_reported:bool_or',
                                          'days:avg', 'product_code:count_distinct'], [])
        sums = group[0] if group else {}
        # No considerar los Dias=0 asociados a Fecha=null como un movimiento
        # del día de hoy; esos productos van en una categoría independiente.
        dated_domain = list(domain) + [('movement_date', '!=', False)]
        dated_group = stock.read_group(dated_domain, ['days:avg'], [])
        dated_days = (dated_group[0].get('days') or 0) if dated_group else 0
        missing_dates = stock.search_count(list(domain) + [('movement_date', '=', False)])
        # read_group de categorías con límite suficiente para rangos habituales.
        comparison_fields = ['frequency:sum', 'stock_qty:sum', 'income_qty:sum', 'income_reported:bool_or']
        brands = stock.read_group(domain, comparison_fields, ['brand'], lazy=False)
        brands.sort(key=lambda x: (-x.get('frequency', 0), x.get('brand') or ''))
        # La agregación count_distinct cuenta SKU únicos sin materializar todos los grupos.
        aging = []
        for label, lower, upper in (
                ('0–30 días', 0, 30), ('31–60 días', 31, 60),
                ('61–89 días', 61, 89), ('90+ días', 90, None)):
            extra = list(dated_domain) + [('days', '>=', lower)]
            if upper is not None:
                extra.append(('days', '<=', upper))
            aging.append({'name': label, 'value': stock.search_count(extra)})
        aging.append({'name': 'Sin último movimiento', 'value': missing_dates})
        result['metrics'] = {
            'products': sums.get('product_code', 0), 'stock': sums.get('stock_qty', 0),
            'frequency': sums.get('frequency', 0), 'income': sums.get('income_qty', 0),
            'sales': sums.get('sales_qty', 0) if sums.get('sales_reported') else None,
            'missing_sales': stock.search_count(list(domain) + [('sales_reported', '=', False)]),
            'missing_income': stock.search_count(list(domain) + [('income_reported', '=', False)]),
            'days': round(dated_days), 'old': aging[3]['value'],
        }
        result['aging'] = aging
        line_groups = stock.read_group(domain, ['frequency:sum'], ['line_name'], lazy=False)
        result['lines'] = [
            {'name': entry['line_name'] or 'SIN LÍNEA', 'frequency': entry['frequency'] or 0}
            for entry in sorted(line_groups, key=lambda g: (-(g['frequency'] or 0), g['line_name'] or ''))
        ]
        # Frecuencia total de movimientos por bodega, calculada sobre TODOS
        # los ítems filtrados y autorizados; no solo los 50 de la tabla.
        # Agrupar por código y nombre evita fusionar bodegas distintas con
        # el mismo nombre y mantiene visible el nombre comercial de la API.
        warehouse_groups = stock.read_group(
            domain, comparison_fields,
            ['warehouse_code', 'warehouse_name'],
            lazy=False,
        )
        result['warehouses'] = [
            {'code': entry.get('warehouse_code') or '',
             'name': entry.get('warehouse_name') or entry.get('warehouse_code') or 'SIN BODEGA',
             'frequency': entry.get('frequency', 0),
             'stock': entry.get('stock_qty', 0),
             'income': entry.get('income_qty', 0) if entry.get('income_reported') else None}
            for entry in sorted(
                warehouse_groups,
                key=lambda entry: (-(entry.get('frequency') or 0),
                                   entry.get('warehouse_name') or '',
                                   entry.get('warehouse_code') or ''),
            )
        ]
        result['brands'] = [{'name': item['brand'] or 'SIN MARCA',
                             'stock': item.get('stock_qty', 0),
                             'frequency': item.get('frequency', 0),
                             'income': item.get('income_qty', 0) if item.get('income_reported') else None}
                            for item in brands]
        # Los 10 últimos movimientos más antiguos se buscan entre todos los
        # registros filtrados y autorizados, no entre el Top 50 por Frecuencia.
        # Los registros sin Fecha se excluyen: no tienen antigüedad verificable.
        result['recent_movements'] = stock.search_read(
            dated_domain,
            ['id', 'product_code', 'product_name', 'warehouse_name', 'movement_date',
             'frequency'],
            limit=10, order='movement_date asc, id asc',
        )
        result['last_movement_date'] = (result['recent_movements'][0]['movement_date']
                                        if result['recent_movements'] else False)
        # Mostrar por separado los productos a los que getstockmov no asigna
        # Fecha. Siguen visibles en el ranking, pero no en los movimientos
        # fechados ni como productos de antigüedad 0-30 días.
        result['missing_dates'] = missing_dates
        result['charts'] = {
            key: self._product_chart(stock, domain, key) for key in _PRODUCT_CHARTS
        }
        result['options'] = self._filter_options(stock, scope_domain, mapping)
        return result

    @api.model
    def _filter_options(self, stock, domain, mapping):
        # Se calculan desde el alcance autorizado (sin exponer bodegas ajenas).
        result = {}
        for key, field in mapping.items():
            groups = stock.read_group(domain, [field], [field], lazy=False)
            result[key] = sorted([g[field] for g in groups if g.get(field)])
        return result
