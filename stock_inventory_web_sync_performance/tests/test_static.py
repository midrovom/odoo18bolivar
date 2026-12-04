"""Standalone contract tests; run python -m unittest discover -s tests -v.
Mocks validate extension wiring, not Odoo/PostgreSQL transaction semantics.
"""
import ast
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest

SRC = Path(__file__).resolve().parents[1] / 'models' / 'inventory_web_sync.py'


class Cursor:
    def __init__(self, lock=True):
        self.lock = lock
        self.commits = self.rollbacks = self.closes = 0
        self.sql = []
    def execute(self, query, args):
        self.sql.append((query, args))
    def fetchone(self):
        return (self.lock,)
    def fetchall(self):
        return [(7,)]
    def savepoint(self):
        return nullcontext()
    def commit(self):
        self.commits += 1
    def rollback(self):
        self.rollbacks += 1
    def close(self):
        self.closes += 1


class RunLog:
    id = 123
    def __init__(self):
        self.values = []
    def sudo(self):
        return self
    def write(self, vals):
        self.values.append(vals)
    def browse(self, id_):
        assert id_ == self.id
        return self


class Templates:
    def __init__(self):
        self.invalidated = []
        self.notified = []
        self.ids = []
    def sudo(self): return self
    def with_company(self, company): return self
    def browse(self, ids):
        self.ids = ids
        return self
    def flush_recordset(self, fields): pass
    def invalidate_recordset(self, fields, flush=True): self.invalidated.append((fields, flush))
    def modified(self, fields): self.notified.extend(fields)


class Env:
    uid = 1
    uid_origin = None
    su = True
    context = {}
    def __init__(self, cr, registry, shared):
        self.cr, self.registry, self.shared = cr, registry, shared
    def __getitem__(self, name):
        if name == 'ir.config_parameter':
            return SimpleNamespace(sudo=lambda: SimpleNamespace(get_param=lambda key, default: self.shared['params'].get(key, default)))
        if name == 'stock.inventory.web.log': return self.shared['log']
        if name == 'product.template': return self.shared['templates']
        if name in self.shared: return self.shared[name]
        raise KeyError(name)


class Parent:
    def __init__(self, env): self.env = env
    def _check_sync_access(self): pass
    def with_env(self, env): return type(self)(env)
    def sync_api(self, api_id, execution_type='manual'):
        data = self.env.shared
        for i in range(2):
            if i == 1 and data.get('fail'):
                raise RuntimeError('test interruption')
            self._flush_last_sync({7}, 1)
            self._flush_product_logs([{'state':'unchanged'}, {'state':'updated'}, {'state':'warning'}, {'state':'error'}], data['log'])
        return {'updated': 8, 'warnings': 2, 'errors': 2}
    def _api_request_config(self, api_record):
        return {'url': 'fake'}
    @staticmethod
    def _fetch_inventory_http(config):
        return config['test_items']
    def _warehouse_locations(self, by_code):
        return {code: {wh.lot_stock_id.id} for code, wh in by_code.items()}
    def _create_log(self, api_record, result, notes, total=0, run_log=None):
        self.env.shared['summary'] = (result.copy(), notes)
    def _flush_last_sync(self, pending_ids, company):
        self.env.shared['parent_dates'] += 1
        pending_ids.clear()
    def _flush_product_logs(self, buffer, run_log):
        self.env.shared['history'].extend(buffer)
        buffer.clear()
    def _emit_product_audit(self, *args):
        self.env.shared['audit'].append(args[-2])


class WarehouseModel:
    def __init__(self, records=(), fail=()):
        self.records = list(records)
        self.fail = set(fail)
        self.created = []
    def sudo(self): return self
    def with_company(self, company):
        self.company = company
        return self
    def with_context(self, **kw): return self
    def search(self, domain):
        assert domain == [('company_id', '=', self.company.id)]
        return [wh for wh in self.records if wh.company_id == self.company.id]
    def create(self, vals):
        if vals['code'] in self.fail:
            raise ValueError('simulated create failure')
        self.created.append(dict(vals))
        wh = SimpleNamespace(**vals, id=100+len(self.created), active=True,
                             lot_stock_id=SimpleNamespace(id=200+len(self.created)))
        self.records.append(wh)
        return wh


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.caller, self.worker = Cursor(), Cursor()
        self.shared = {'params':{}, 'log':RunLog(), 'templates':Templates(), 'history':[], 'audit':[], 'parent_dates':0}
        self.registry = SimpleNamespace(cursor=lambda: self.worker)
        env_factory = lambda cr, uid, context, **kw: Env(cr, self.registry, self.shared)
        tree = ast.parse(SRC.read_text())
        # Replace only the unavailable Odoo import, leaving extension source intact.
        tree.body = [node for node in tree.body if not (isinstance(node, ast.ImportFrom) and node.module == 'odoo')]
        ns = {'__name__':'__main__', 'api':SimpleNamespace(model=lambda fn: fn, Environment=env_factory),
              'models':SimpleNamespace(Model=Parent), 'fields':SimpleNamespace(Datetime=SimpleNamespace(now=lambda: '2026-11-26 00:00:00'))}
        exec(compile(tree, str(SRC), 'exec'), ns)
        self.ns = ns
        self.service = ns['StockInventoryWebSync'](Env(self.caller, self.registry, self.shared))
        self.shared['params'][ns['_PREFIX']+'pause_seconds'] = '0'

    def test_batch_commits_and_filtered_history(self):
        result = self.service.sync_api(23, 'cron')
        self.assertEqual(result['updated'], 8)
        self.assertEqual(self.caller.commits, 0)
        self.assertEqual(self.worker.commits, 3)  # two lots plus final summary
        self.assertEqual(self.worker.closes, 1)
        self.assertEqual([r['state'] for r in self.shared['history']], ['updated','warning','error']*2)
        self.assertEqual(self.shared['templates'].notified, ['inventory_web_last_sync']*2)
        for sql, _ in self.worker.sql:
            self.assertIn('SET inventory_web_last_sync', sql)
            self.assertNotIn('write_date', sql)
        self.assertIsNone(self.ns['_RUN'].get())

    def test_concurrent_call_skipped(self):
        self.caller.lock = False
        result = self.service.sync_api(23)
        self.assertEqual(result['warnings'], 1)
        self.assertEqual(self.worker.commits, 0)
        self.assertEqual(self.worker.closes, 0)

    def test_interruption_keeps_previous_lot(self):
        self.shared['fail'] = True
        with self.assertRaises(RuntimeError):
            self.service.sync_api(23)
        self.assertEqual(self.worker.commits, 2)  # one lot and interruption marker
        self.assertEqual(self.worker.rollbacks, 1)
        self.assertEqual(self.shared['log'].values[-1]['state'], 'error')
        self.assertEqual(self.caller.commits, 0)
        self.assertIsNone(self.ns['_RUN'].get())

    def test_optional_original_history_and_timestamp(self):
        prefix = self.ns['_PREFIX']
        self.shared['params'].update({prefix+'keep_unchanged_history':'True', prefix+'preserve_write_date':'False'})
        self.service.sync_api(23)
        self.assertEqual(len(self.shared['history']), 8)
        self.assertEqual(self.shared['parent_dates'], 2)
        self.assertEqual(self.worker.sql, [])

    def test_hooks_do_not_commit_outside_private_cursor(self):
        rows = [{'state':'unchanged'}]
        self.service._flush_last_sync({7}, 1)
        self.service._flush_product_logs(rows, self.shared['log'])
        self.assertEqual(self.caller.commits, 0)
        self.assertEqual(len(self.shared['history']), 1)

    def test_audit_retains_warning(self):
        run = self.ns['_Run'](self.caller, False, False, True, 0)
        token = self.ns['_RUN'].set(run)
        try:
            for state in ['unchanged', 'updated', 'warning', 'error', 'created']:
                self.service._emit_product_audit(None,None,'SKU',{}, {},state,0)
        finally:
            self.ns['_RUN'].reset(token)
        self.assertEqual(self.shared['audit'], ['updated','warning','error','created'])


    def _warehouse_run(self, existing=(), fail=()):
        wh_model = WarehouseModel(existing, fail)
        company = SimpleNamespace(id=2)
        self.shared['stock.warehouse'] = wh_model
        self.shared['res.company'] = SimpleNamespace(sudo=lambda: SimpleNamespace(
            browse=lambda id_: SimpleNamespace(exists=lambda: company if id_ == 2 else False)))
        run = self.ns['_Run'](self.caller, False, False, True, 0)
        return run, wh_model, company

    def test_warehouse_collection_zero_and_invalid(self):
        codes, rejected = set(), set()
        self.ns['_collect_warehouse_codes']([
            {'codigo':'SKU', 'Bodegas': [{'Bodega':' abs ', 'StockBodega':0},
                {'Bodega':'ANT','StockBodega':12}, {'Bodega':'ABS','StockBodega':0},
                {'Bodega':'TOOLONG','StockBodega':0}, {'Bodega':'NAN','StockBodega':'nan'},
                {'Bodega':'NEG','StockBodega':-1}, {'Bodega':'BAD','StockBodega':True}]},
            {'codigo':'', 'Bodegas':[{'Bodega':'SKIP','StockBodega':0}]},
            {'codigo':'SKU2','Bodegas':None}, None], codes, rejected)
        self.assertEqual(codes, {'ABS','ANT'})
        self.assertEqual(rejected, {'TOOLONG'})

    def test_two_feeds_create_once_before_locations(self):
        existing = SimpleNamespace(id=11, code='ABS', company_id=2,
                                   lot_stock_id=SimpleNamespace(id=51), active=True)
        other = SimpleNamespace(id=12, code='ANT', company_id=3, active=True)
        run, model, company = self._warehouse_run([existing, other])
        token = self.ns['_RUN'].set(run)
        try:
            for entries in [[('ABS',0),('ANT',12)], [('ANT',12),('NAJ',0)]]:
                config = self.service._api_request_config(SimpleNamespace(company_id=company))
                config['test_items'] = [{'codigo':'SKU','Bodegas':[
                    {'Bodega':code,'StockBodega':qty} for code,qty in entries]}]
                self.assertIs(self.service._fetch_inventory_http(config), config['test_items'])
            mapping = {'ABS':existing}
            locations = self.service._warehouse_locations(mapping)
            self.assertEqual(set(locations), {'ABS','ANT','NAJ'})
            self.assertEqual(model.created, [
                {'name':'Almacén ANT','code':'ANT','company_id':2},
                {'name':'Almacén NAJ','code':'NAJ','company_id':2}])
            self.service._warehouse_locations(mapping)
            self.assertEqual(len(model.created),2)
            result = {'warnings':0}
            self.service._create_log(None,result,['original'])
            self.assertEqual(len(self.shared['summary'][1]),3)
            self.assertEqual(result['warnings'],0)
        finally:
            self.ns['_RUN'].reset(token)

    def test_archived_ambiguous_failure_and_continue(self):
        existing = [SimpleNamespace(code='abs', company_id=2, active=False),
                    SimpleNamespace(code='DUP', company_id=2, active=True),
                    SimpleNamespace(code='dup', company_id=2, active=True)]
        run, model, _ = self._warehouse_run(existing, fail={'ERR'})
        run.warehouse_company_ids.add(2)
        run.warehouse_feeds.append(({'ABS','DUP','ERR','RIO'}, {'TOOLONG'}))
        token = self.ns['_RUN'].set(run)
        try:
            mapping = {}
            self.assertEqual(set(self.service._warehouse_locations(mapping)), {'RIO'})
            self.assertEqual(len(model.created),1)
            result = {'warnings':0}
            self.service._create_log(None,result,[])
            self.assertEqual(result['warnings'],4)
            self.assertEqual(len(self.shared['summary'][1]),5)
        finally:
            self.ns['_RUN'].reset(token)

    def test_creation_disabled_and_mixed_companies(self):
        run, model, company = self._warehouse_run()
        run.auto_create_warehouses = False
        token = self.ns['_RUN'].set(run)
        try:
            config = self.service._api_request_config(SimpleNamespace(company_id=company))
            self.assertNotIn('_invperf_warehouse_feed',config)
            self.assertEqual(self.service._warehouse_locations({}),{})
            run.auto_create_warehouses = True
            run.warehouse_company_ids.update({2,3})
            run.warehouse_feeds.append(({'ABS'},set()))
            self.assertEqual(self.service._warehouse_locations({}),{})
            self.assertEqual(model.created,[])
        finally:
            self.ns['_RUN'].reset(token)


if __name__ == '__main__':
    unittest.main()
