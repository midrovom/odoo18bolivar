# -*- coding: utf-8 -*-
"""Completar las fichas por código sin descargar el catálogo dentro de getstockmov."""
import logging
import time
from itertools import zip_longest

from odoo import api, fields, models, _, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

BATCH_SIZE = 5
START_BUDGET = 18  # Segundos máximos para comenzar otro producto del mismo lote.
CRON_ID = 'analytics_sales_gerente_ventas.ir_cron_analytics_inventory_catalog'

# La lista de trabajo se deriva de la última instantánea. No se replican las filas
# de las bodegas ni se leen los adjuntos del filestore para saber qué falta.
_INVENTORY = """
    WITH inventory AS (
        SELECT DISTINCT product_code
          FROM analytics_sales_stock_move
         WHERE company_id = %(company)s
           AND product_code <> ''
    ), catalog AS (
        SELECT i.product_code, s.retry_after,
               CASE WHEN s.failed_source = %(source)s THEN 'retry'
                    WHEN s.source_key = %(source)s AND s.saved_at IS NOT NULL THEN 'ready'
                    ELSE 'new' END AS state
          FROM inventory i
          LEFT JOIN analytics_sales_product_sheet s
            ON s.company_id = %(company)s AND s.product_code = i.product_code
    )
"""


class InventoryCatalogSettings(models.Model):
    _inherit = 'analytics.sales.settings'

    stock_sheet_progress = fields.Char(string='Estado del inventario web', compute='_compute_stock_sheet_progress')

    def _catalog_parameters(self):
        self.ensure_one()
        self.env['analytics.sales.stock.move'].flush_model(['company_id', 'product_code'])
        self.env['analytics.sales.product.sheet'].flush_model([
            'company_id', 'product_code', 'failed_source', 'source_key', 'saved_at', 'retry_after'])
        return {'company': self.company_id.id, 'source': self._sheet_source_key()}

    def _catalog_counts(self):
        self.ensure_one()
        self.env.cr.execute(_INVENTORY + """
            SELECT count(*) AS total,
                   count(*) FILTER (WHERE state='ready') AS ready,
                   count(*) FILTER (WHERE state='new') AS pending,
                   count(*) FILTER (WHERE state='retry') AS retry
              FROM catalog
        """, self._catalog_parameters())
        return self.env.cr.dictfetchone()

    @api.depends('company_id', 'stock_sheet_source', 'stock_web_url', 'stock_image_url', 'stock_web_enabled')
    def _compute_stock_sheet_progress(self):
        for config in self:
            if (config.stock_sheet_source != 'web' or not config.company_id or
                    config.company_id != self.env.company or not config.stock_web_url):
                config.stock_sheet_progress = False
                continue
            stats = config._catalog_counts()
            config.stock_sheet_progress = _(
                '%(ready)s de %(total)s códigos con ficha · %(pending)s pendientes · %(retry)s en reintento',
                **stats)

    def action_schedule_inventory_sheets(self):
        self.ensure_one()
        self.check_access('write')
        self._check_settings_company()
        if self.stock_sheet_source != 'web':
            raise UserError(_('La ficha se consulta directamente en Inventario de Odoo.'))
        if not self._uses_web_catalog():
            raise UserError(_('Activa las fichas web de todo el inventario y guarda la dirección de la tienda.'))
        cron = self.env.ref(CRON_ID).sudo()
        if not cron.active:
            raise UserError(_('La acción planificada de fichas web está inactiva. Actívala en Ajustes.'))
        todo = self.sudo()._catalog_todo()
        if todo:
            cron._trigger()
            message = _('Odoo procesará los códigos pendientes por lotes. Puedes seguir usando el inventario.')
        else:
            message = _('No hay códigos disponibles para procesar ahora. Se respetan los plazos de reintento.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': _('Fichas de todo el inventario'), 'message': message, 'type': 'info', 'sticky': False,
        }}

    def _catalog_todo(self):
        self.ensure_one()
        if not self._uses_web_catalog():
            return []
        params = self._catalog_parameters()
        params.update(now=fields.Datetime.now(), size=BATCH_SIZE)
        self.env.cr.execute(_INVENTORY + """
            SELECT product_code
              FROM catalog
             WHERE state = 'new'
                OR (state = 'retry' AND (retry_after IS NULL OR retry_after <= %(now)s))
             ORDER BY (state = 'retry'), retry_after NULLS FIRST, product_code
             LIMIT %(size)s
        """, params)
        return [row[0] for row in self.env.cr.fetchall()]

    @api.model
    def _cron_fill_inventory_sheets(self):
        """Tarea técnica. No se usa un perfil humano para acceder a otras compañías."""
        if not self.env.su:
            raise AccessError(_('Solo la tarea programada puede preparar el catálogo completo.'))
        configs = self.search([('stock_sheet_source', '=', 'web'), ('stock_web_enabled', '=', True),
                               ('stock_web_url', '!=', False)],
                              order='company_id')
        if not configs:
            return 0
        start = time.monotonic()
        # Distribuir el presupuesto de trabajo entre compañías, incluso si una tienda es lenta.
        offset = int(time.time() // 60) % len(configs)
        ordered = list(configs[offset:]) + list(configs[:offset])
        queues = [[(item.company_id.id, code) for code in item._catalog_todo()] for item in ordered]
        done = 0
        for turn in zip_longest(*queues):
            for job in turn:
                if not job:
                    continue
                if done >= BATCH_SIZE or time.monotonic() - start >= START_BUDGET:
                    return done
                company_id, code = job
                done += 1
                try:
                    # Cada referencia confirma solo su ficha y libera el bloqueo enseguida.
                    with self.env.registry.cursor() as cr:
                        scoped = api.Environment(cr, SUPERUSER_ID, {'allowed_company_ids': [company_id]})
                        scoped['analytics.sales.settings']._prepare_inventory_code(code)
                except Exception:
                    _logger.exception('Error al guardar una ficha de inventario, compañía %s', company_id)
        return done

    @api.model
    def _prepare_inventory_code(self, code):
        if not self.env.su:
            raise AccessError(_('Se requiere el usuario técnico.'))
        report = self.env['analytics.sales.stock.report']
        config = report._sheet_config()
        if not config or not config._uses_web_catalog():
            return 'disabled'
        # Pudo cambiar la instantánea o completarse la ficha mientras transcurría el lote.
        if not self.env['analytics.sales.stock.move'].search([
                ('company_id', '=', self.env.company.id), ('product_code', '=', code)], limit=1, order='id'):
            return 'removed'
        return report._read_or_fetch_sheet(config, code, role=None)['state']
