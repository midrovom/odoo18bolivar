# -*- coding: utf-8 -*-
"""Extension of stock_inventory_web_sync 18.0.1.17.0 (Odoo 18).

The parent owns the HTTP, catalog merge, price and inventory rules. This
extension changes transaction boundaries, technical audit operations and
creates missing warehouses before stock batches are prepared.
"""
import logging
import math
import time
from contextlib import closing
from contextvars import ContextVar
from dataclasses import dataclass, field

from odoo import api, fields, models

_logger = logging.getLogger(__name__)
# DB-wide, transaction-scoped advisory lock; no persistent session locks.
_LOCK_KEY = (193720416, 160117)
_PREFIX = 'stock_inventory_web_sync_performance.'
_RUN = ContextVar('inventory_web_performance_run', default=None)


@dataclass
class _Run:
    cursor: object
    keep_unchanged: bool
    full_server_audit: bool
    preserve_write_date: bool
    pause: float
    batch_ready: bool = False
    batches: int = 0
    committed_run_id: int = 0
    omitted: int = 0
    committed_omitted: int = 0
    rows: int = 0
    committed_rows: int = 0
    auto_create_warehouses: bool = True
    warehouse_company_ids: set = field(default_factory=set)
    warehouse_feeds: list = field(default_factory=list)
    warehouse_notes: list = field(default_factory=list)
    warehouse_warnings: list = field(default_factory=list)


def _enabled(value):
    return str(value).strip().lower() in ('1', 'true', 'yes', 'on')


def _pause(value):
    try:
        return min(5.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return 0.10


def _collect_warehouse_codes(items, codes, rejected):
    """Pure JSON inspection, safe in the parent's HTTP worker threads."""
    for item in items:
        if not isinstance(item, dict) or not str(item.get('codigo') or '').strip():
            continue
        records = item.get('Bodegas')
        if not isinstance(records, list):
            continue
        for rec in records:
            if not isinstance(rec, dict):
                continue
            raw = rec.get('Bodega')
            if not isinstance(raw, str) or not raw.strip():
                continue
            code = raw.strip().upper()
            # Odoo 18 stock.warehouse.code has size=5. Never truncate.
            if len(code) > 5 or any(c.isspace() or not c.isprintable() for c in code):
                rejected.add(code[:80])
                continue
            qty = rec.get('StockBodega')
            if isinstance(qty, bool):
                continue
            try:
                qty = float(qty)
            except (TypeError, ValueError, OverflowError):
                continue
            if math.isfinite(qty) and qty >= 0:
                codes.add(code)


class StockInventoryWebSync(models.Model):
    _inherit = 'stock.inventory.web.sync'

    def _invperf_run(self):
        run = _RUN.get()
        # Never activate commit hooks based on a client-supplied context flag.
        return run if run and run.cursor is self.env.cr else None

    @api.model
    def sync_api(self, api_id, execution_type='manual'):
        self._check_sync_access()
        # Parent sync_inventory_web_products has a savepoint around this call.
        # Acquire the lock on that original transaction, never commit it here.
        # Shared templates may span companies, hence one lock per database.
        self.env.cr.execute('SELECT pg_try_advisory_xact_lock(%s, %s)', _LOCK_KEY)
        if not self.env.cr.fetchone()[0]:
            _logger.warning('[INV_WEB_PERF] OMITIDA_OCUPADA api_id=%s origen=%s', api_id, execution_type)
            return dict(created=0, updated=0, modified=0, unchanged=0,
                        stocks=0, warnings=1, errors=0)

        params = self.env['ir.config_parameter'].sudo()
        keep = _enabled(params.get_param(_PREFIX + 'keep_unchanged_history', 'False'))
        audit = _enabled(params.get_param(_PREFIX + 'full_server_audit', 'False'))
        preserve = _enabled(params.get_param(_PREFIX + 'preserve_write_date', 'True'))
        pause = _pause(params.get_param(_PREFIX + 'pause_seconds', '0.10'))

        # Dedicated cursor/Environment. No ORM records cross cursors; the
        # original implementation receives only the same primitive arguments.
        with closing(self.env.registry.cursor()) as work_cr:
            work_env = api.Environment(work_cr, self.env.uid, dict(self.env.context),
                                       su=self.env.su, uid_origin=self.env.uid_origin)
            service = self.with_env(work_env)
            run = _Run(work_cr, keep, audit, preserve, pause)
            run.auto_create_warehouses = _enabled(params.get_param(
                _PREFIX + 'auto_create_warehouses', 'True'))
            token = _RUN.set(run)
            started = time.monotonic()
            try:
                _logger.info('[INV_WEB_PERF] INICIO api_id=%s origen=%s', api_id, execution_type)
                result = super(StockInventoryWebSync, service).sync_api(api_id, execution_type=execution_type)
                # The parent's definitive summary is written after the last lot.
                work_cr.commit()
                _logger.info('[INV_WEB_PERF] FIN_CONFIRMADO api_id=%s lotes=%s '
                             'historial_sin_cambios_omitido=%s segundos=%.2f resultado=%s',
                             api_id, run.batches, run.committed_omitted,
                             time.monotonic() - started, result)
                return result
            except Exception:
                work_cr.rollback()
                if run.committed_run_id:
                    try:
                        work_env['stock.inventory.web.log'].sudo().browse(run.committed_run_id).write({
                            'state': 'error',
                            'details': ('Sincronización interrumpida. Lotes confirmados: %s; '
                                        'registros de producto procesados en ellos: %s. '
                                        'Los lotes anteriores permanecen guardados. '
                                        'La siguiente ejecución revisará el catálogo completo. '
                                        'Consulte odoo.log para el error y los detalles.') %
                                       (run.batches, run.committed_rows),
                        })
                        work_cr.commit()
                    except Exception:
                        work_cr.rollback()
                        _logger.exception('[INV_WEB_PERF] ERROR_MARCAR_INTERRUPCION ejecucion_id=%s',
                                          run.committed_run_id)
                _logger.exception('[INV_WEB_PERF] INTERRUMPIDA api_id=%s lotes_confirmados=%s',
                                  api_id, run.batches)
                raise
            finally:
                _RUN.reset(token)

    @api.model
    def _api_request_config(self, api_record):
        config = super()._api_request_config(api_record)
        run = self._invperf_run()
        if run and run.auto_create_warehouses:
            # One independent pair of sets per HTTP request. Workers receive
            # only plain data, never a cursor, environment or recordset.
            feed = (set(), set())
            run.warehouse_feeds.append(feed)
            run.warehouse_company_ids.add(api_record.company_id.id)
            config['_invperf_warehouse_feed'] = feed
        return config

    def _fetch_inventory_http(self, config):
        # Parent is a static HTTP-only function. No ORM access in this hook:
        # the parent can invoke it concurrently for distinct price APIs.
        items = super()._fetch_inventory_http(config)
        feed = config.get('_invperf_warehouse_feed')
        if feed is not None:
            _collect_warehouse_codes(items, *feed)
        return items

    @api.model
    def _warehouse_locations(self, by_code):
        run = self._invperf_run()
        if run and run.auto_create_warehouses and run.warehouse_feeds:
            # This parent hook runs once, AFTER all HTTP futures finish and
            # BEFORE the first batch or stock prefetch. Mutate the parent's
            # actual mapping so links, zero-stock rules and quants see the
            # new warehouses from the first SKU onward.
            self._invperf_create_missing_warehouses(run, by_code)
        return super()._warehouse_locations(by_code)

    @api.model
    def _invperf_create_missing_warehouses(self, run, by_code):
        codes, rejected = set(), set()
        for feed_codes, feed_rejected in run.warehouse_feeds:
            codes.update(feed_codes)
            rejected.update(feed_rejected)
        run.warehouse_feeds.clear()
        if len(run.warehouse_company_ids) != 1 or not all(run.warehouse_company_ids):
            return
        company_id = next(iter(run.warehouse_company_ids))
        company = self.env['res.company'].sudo().browse(company_id).exists()
        if not company:
            return

        def warning(message):
            run.warehouse_warnings.append(message)
            _logger.warning('[INV_WEB_PERF] BODEGA_OMITIDA empresa_id=%s %s', company_id, message)

        for code in sorted(rejected - set(by_code)):
            warning('Código de bodega inválido para creación automática (máximo 5 caracteres, '
                    'sin espacios internos): %r.' % code)
        missing = codes - set(by_code)
        if not missing:
            return
        Warehouse = self.env['stock.warehouse'].sudo().with_company(company)
        # Include archived records and ambiguous case/space variants. Do not
        # override the parent's resolution, reactivate or create duplicates.
        existing = Warehouse.with_context(active_test=False).search([
            ('company_id', '=', company_id),
        ])
        occupied = {str(wh.code or '').strip().upper() for wh in existing}
        for code in sorted(missing):
            if code in occupied:
                warning('Bodega %s ya existe, pero está archivada o no pudo resolverse '
                        'de forma segura; no se crea ni se reactiva.' % code)
                continue
            try:
                with self.env.cr.savepoint():
                    wh = Warehouse.with_context(active_test=True).create({
                        'name': 'Almacén %s' % code,
                        'code': code,
                        'company_id': company_id,
                    })
                    if not wh.lot_stock_id or not wh.active:
                        raise ValueError('El almacén creado no tiene stock principal activo.')
                # Update only after the savepoint closes successfully.
                by_code[code] = wh
                occupied.add(code)
                message = 'Almacén creado: %s (código %s, ID %s).' % (wh.name, code, wh.id)
                run.warehouse_notes.append(message)
                _logger.info('[INV_WEB_PERF] BODEGA_CREADA empresa_id=%s codigo=%s almacen_id=%s',
                             company_id, code, wh.id)
            except Exception as exc:
                # A single failed warehouse must not abort the catalog; native
                # uniqueness constraints also protect concurrent manual creation.
                warning('No se pudo crear la bodega %s: %s' % (code, exc))
                _logger.exception('[INV_WEB_PERF] BODEGA_CREACION_ERROR empresa_id=%s codigo=%s',
                                  company_id, code)

    @api.model
    def _create_log(self, api_record, result, notes, total=0, run_log=None):
        run = self._invperf_run()
        if run:
            notes = list(notes) + run.warehouse_notes + [
                'ADVERTENCIA: ' + message for message in run.warehouse_warnings]
            result['warnings'] += len(run.warehouse_warnings)
            run.warehouse_notes.clear()
            run.warehouse_warnings.clear()
        return super()._create_log(api_record, result, notes, total=total, run_log=run_log)

    @api.model
    def _preload_product_batch(self, codes, company, pricelist):
        matches, rules = super()._preload_product_batch(codes, company, pricelist)
        if not self._invperf_run() or not matches:
            return matches, rules
        # Parent returns separate recordsets per SKU and then browses each
        # variant separately. Warm the same ORM cache for the entire batch.
        product_ids = sorted({product.id for records in matches.values() for product in records})
        if not product_ids:
            return matches, rules
        Product = self.env['product.product'].sudo().with_company(company).with_context(active_test=False)
        products = Product.browse(product_ids)
        try:
            with self.env.cr.savepoint():
                products.read(['product_tmpl_id', 'active', 'type', 'is_storable', 'tracking',
                               'uom_id', 'inventory_web_warehouse_ids'], load=None)
                templates = products.mapped('product_tmpl_id')
                candidates = ['name', 'inventory_web_line', 'inventory_web_brand',
                              'inventory_web_format', 'inventory_web_mxpallets',
                              'inventory_web_mxplaca', 'inventory_web_mxcaja', 'weight',
                              'peso', 'inventory_web_price_1', 'inventory_web_price_2',
                              'inventory_web_stock_total', 'inventory_web_last_sync',
                              'list_price']
                stored = [name for name in candidates if name in templates._fields
                          and templates._fields[name].store]
                if stored:
                    templates.read(stored, load=None)
        except Exception:
            # Prefetch is an optimization, not a prerequisite. Retain the
            # parent's per-SKU reads and validation if another addon interferes.
            _logger.warning('[INV_WEB_PERF] PRECARGA_OPCIONAL_ERROR', exc_info=True)
        return matches, rules

    @api.model
    def _flush_last_sync(self, pending_ids, company):
        run = self._invperf_run()
        if not run:
            return super()._flush_last_sync(pending_ids, company)
        # This exact parent version calls this hook at the end of each lot,
        # before flushing its buffered history. Arm only that batch boundary.
        run.batch_ready = True
        if not run.preserve_write_date or not pending_ids:
            return super()._flush_last_sync(pending_ids, company)
        ids = sorted(pending_ids)
        templates = self.env['product.template'].sudo().with_company(company).browse(ids)
        try:
            with self.env.cr.savepoint():
                templates.flush_recordset(['inventory_web_last_sync'])
                # Only the informational timestamp, never prices or stock.
                # Preserve write_date/write_uid and notify ORM dependencies.
                stamp = fields.Datetime.now()
                self.env.cr.execute('''
                    UPDATE product_template
                       SET inventory_web_last_sync = %s
                     WHERE id = ANY(%s)
                       AND inventory_web_last_sync IS DISTINCT FROM %s
                    RETURNING id
                ''', (stamp, ids, stamp))
                changed = templates.browse([row[0] for row in self.env.cr.fetchall()])
                changed.invalidate_recordset(['inventory_web_last_sync'], flush=False)
                changed.modified(['inventory_web_last_sync'])
            pending_ids.clear()
        except Exception:
            # Match original best-effort semantics, retaining ORM fallback.
            _logger.exception('[INV_WEB_PERF] FECHA_SQL_ERROR; se usa el ORM original')
            super()._flush_last_sync(pending_ids, company)

    @api.model
    def _flush_product_logs(self, buffer, run_log):
        run = self._invperf_run()
        if not run:
            return super()._flush_product_logs(buffer, run_log)
        run.rows += len(buffer)
        if not run.keep_unchanged:
            original_count = len(buffer)
            buffer[:] = [entry for entry in buffer if entry.get('state') != 'unchanged']
            run.omitted += original_count - len(buffer)
        result = super()._flush_product_logs(buffer, run_log)
        if not run.batch_ready:
            return result
        run.batch_ready = False
        next_batch = run.batches + 1
        # An incomplete run must not appear as successful if the process dies.
        # Parent writes final, exact counters and state at API_FIN.
        run_log.sudo().write({
            'state': 'warning',
            'details': ('Sincronización en curso o interrumpida antes del resumen final. '
                        'Lotes confirmados: %s; registros de producto procesados: %s. '
                        'Los contadores de cabecera se completan al finalizar.') % (next_batch, run.rows),
        })
        self.env.cr.commit()
        run.batches = next_batch
        run.committed_run_id = run_log.id
        run.committed_rows = run.rows
        run.committed_omitted = run.omitted
        _logger.info('[INV_WEB_PERF] LOTE_CONFIRMADO ejecucion_id=%s lote=%s '
                     'registros_producto=%s historial_omitido=%s',
                     run_log.id, run.batches, run.committed_rows, run.committed_omitted)
        if run.pause:
            time.sleep(run.pause)
        return result

    @api.model
    def _emit_product_audit(self, run_log, api_record, code, item, trace, state, stocks):
        run = self._invperf_run()
        if not run or run.full_server_audit:
            return super()._emit_product_audit(run_log, api_record, code, item, trace, state, stocks)
        if state == 'unchanged':
            return
        # Keep the parent product line with original warehouse counts/prices,
        # including all details of changed/warning/error products. The usual
        # high-volume unchanged products have already been suppressed.
        return super()._emit_product_audit(run_log, api_record, code, item, trace, state, stocks)

    @api.model
    def _current_wh_stock(self, product, warehouse, company):
        if not self._invperf_run():
            return super()._current_wh_stock(product, warehouse, company)
        Quant = self.env['stock.quant'].sudo().with_company(company)
        # Same domain and result as parent, without invalidating every quant.
        quants = Quant.search([
            ('company_id', '=', company.id),
            ('product_id', '=', product.id),
            ('location_id', 'child_of', warehouse.lot_stock_id.id),
            ('location_id.usage', '=', 'internal'),
        ])
        quants.invalidate_recordset(['quantity'])
        return sum(quants.mapped('quantity'))
