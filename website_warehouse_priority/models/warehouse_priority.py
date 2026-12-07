from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare, float_round


class WebsiteWarehousePriority(models.Model):
    _name = 'website.warehouse.priority'
    _description = 'Prioridad de Bodegas por Sitio Web'
    _order = 'website_id, priority_order, warehouse_id'
    _sql_constraints = [
        ('unique_website_warehouse', 'unique(website_id, warehouse_id)',
         'Ya existe una configuración para esta bodega en este sitio web.'),
        ('unique_website_priority', 'unique(website_id, priority)',
         'Solo se permite una bodega por nivel de prioridad en cada sitio web.'),
    ]

    website_id = fields.Many2one('website', string='Sitio Web', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='website_id.company_id', store=True, index=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='Bodega', required=True,
                                   ondelete='cascade',
                                   domain="[('company_id', '=', company_id)]")
    priority = fields.Selection([
        ('1', 'Prioridad 1 (Primera)'), ('2', 'Prioridad 2'), ('3', 'Prioridad 3'),
    ], string='Prioridad', default=False)
    priority_order = fields.Integer(compute='_compute_priority_order', store=True, string='Orden')

    @api.depends('priority')
    def _compute_priority_order(self):
        for rec in self:
            rec.priority_order = int(rec.priority) if rec.priority else 99

    @api.constrains('website_id', 'warehouse_id')
    def _check_company(self):
        for rec in self:
            if rec.warehouse_id.company_id != rec.website_id.company_id:
                raise ValidationError(_('La bodega debe pertenecer a la compañía del sitio web.'))

    @api.model
    def get_warehouses_for_website(self, website_id):
        return self.search([('website_id', '=', website_id)])

    def _active_warehouse_records(self):
        return self.filtered(lambda r: r.warehouse_id.active and
                             r.warehouse_id.company_id == r.website_id.company_id)

    def _stock_map(self, products):
        """One grouped query for all requested variants and selected root locations.
        Preserve v16's stock location rule (no child locations).
        """
        active = self._active_warehouse_records()
        locations = active.mapped('warehouse_id.lot_stock_id')
        if not products or not locations:
            return {}
        rows = self.env['stock.quant'].sudo()._read_group([
            ('product_id', 'in', products.ids),
            ('location_id', 'in', locations.ids),
            ('company_id', '=', self[:1].website_id.company_id.id),
        ], ['product_id', 'location_id'], ['quantity:sum', 'reserved_quantity:sum'])
        location_to_wh = {r.warehouse_id.lot_stock_id.id: r.warehouse_id.id for r in active}
        return {(product.id, location_to_wh[location.id]): max(0.0, qty - reserved)
                for product, location, qty, reserved in rows}

    @api.model
    def get_available_qty_for_website(self, product_id, website_id):
        product = self.env['product.product'].browse(product_id).exists()
        records = self.get_warehouses_for_website(website_id)
        return sum(records._stock_map(product).values()) if product else 0.0

    @api.model
    def _get_qty_in_warehouse(self, product_id, warehouse):
        product = product_id if not isinstance(product_id, int) else self.env['product.product'].browse(product_id)
        rows = self.env['stock.quant'].sudo()._read_group([
            ('product_id', '=', product.id), ('location_id', '=', warehouse.lot_stock_id.id),
            ('company_id', '=', warehouse.company_id.id),
        ], [], ['quantity:sum', 'reserved_quantity:sum'])
        return max(0.0, (rows[0][0] or 0) - (rows[0][1] or 0)) if rows else 0.0

    def _resolve_split(self, product, requested_qty, uom, stock):
        """Allocate in the line's UoM, deducting shared remaining base stock.
        A single stock map is shared by all lines of an order.
        """
        records = self._active_warehouse_records()
        ordered = records.filtered('priority').sorted(lambda r: r.priority_order)
        ordered += records.filtered(lambda r: not r.priority).sorted(
            lambda r: (-stock.get((product.id, r.warehouse_id.id), 0.0), r.warehouse_id.id))
        remaining = requested_qty
        result = []
        for rec in ordered:
            wh = rec.warehouse_id
            key = (product.id, wh.id)
            available = product.uom_id._compute_quantity(stock.get(key, 0.0), uom, round=False)
            available = float_round(max(0.0, available), precision_rounding=uom.rounding,
                                    rounding_method='DOWN')
            take = min(remaining, available)
            if float_compare(take, 0, precision_rounding=uom.rounding) > 0:
                result.append((wh, take))
                remaining -= take
            if float_compare(remaining, 0, precision_rounding=uom.rounding) <= 0:
                break
        if float_compare(remaining, 0, precision_rounding=uom.rounding) > 0:
            return []
        for wh, qty in result:
            key = (product.id, wh.id)
            stock[key] = max(0.0, stock.get(key, 0.0) - uom._compute_quantity(
                qty, product.uom_id, round=False))
        return result

    @api.model
    def resolve_stock_split(self, product_id, website_id, requested_qty):
        product = self.env['product.product'].browse(product_id).exists()
        records = self.get_warehouses_for_website(website_id)
        return records._resolve_split(product, requested_qty, product.uom_id,
                                      records._stock_map(product)) if product else []

    def _catalog_product_ids(self):
        active = self._active_warehouse_records()
        locations = active.mapped('warehouse_id.lot_stock_id').ids
        if not locations:
            return []
        # Group by variant and warehouse so catalog and cart agree, even if
        # several quants (including negative ones) exist at the root location.
        self.env['stock.quant'].flush_model(['product_id', 'location_id', 'company_id',
                                             'quantity', 'reserved_quantity'])
        self.env['product.product'].flush_model(['product_tmpl_id'])
        self.env.cr.execute("""
            SELECT DISTINCT pp.product_tmpl_id
              FROM stock_quant sq JOIN product_product pp ON pp.id = sq.product_id
             WHERE sq.location_id IN %s AND sq.company_id = %s
             GROUP BY pp.product_tmpl_id, sq.product_id, sq.location_id
            HAVING SUM(sq.quantity - sq.reserved_quantity) > 0
        """, (tuple(locations), self[:1].website_id.company_id.id))
        return [row[0] for row in self.env.cr.fetchall()]
