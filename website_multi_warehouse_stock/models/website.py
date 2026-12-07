from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class Website(models.Model):
    _inherit = 'website'

    multi_stock_warehouse_ids = fields.Many2many(
        comodel_name='stock.warehouse',
        relation='website_multi_stock_warehouse_rel',
        column1='website_id',
        column2='warehouse_id',
        string='Almacenes para stock web',
        domain="[('company_id', '=', company_id), ('active', '=', True)]",
        help='Almacenes cuyo stock libre se suma para este sitio web. '
             'Si no se selecciona ninguno, se conserva el comportamiento nativo.',
    )

    @api.constrains('multi_stock_warehouse_ids', 'company_id')
    def _check_multi_stock_warehouse_company(self):
        for website in self:
            warehouses = website.with_context(active_test=False).multi_stock_warehouse_ids
            if warehouses.filtered(lambda wh: wh.company_id != website.company_id):
                raise ValidationError(_(
                    'Los almacenes de stock web deben pertenecer a la compañía del sitio web.'
                ))

    def _multi_stock_configured_warehouses(self):
        """Keep an explicit selection even when its warehouses are archived."""
        self.ensure_one()
        return self.sudo().with_context(active_test=False).multi_stock_warehouse_ids

    def _multi_stock_free_qty(self, product):
        """Read the union of selected Odoo warehouse trees in a single computation.

        Odoo 18 stock supports a list of IDs in warehouse_id. Restrict both
        warehouse IDs and company. Never use global stock if a configured
        warehouse is archived or belongs to another company.
        """
        self.ensure_one()
        product.ensure_one()
        company = self.sudo().company_id
        warehouses = self._multi_stock_configured_warehouses().filtered(
            lambda wh: wh.active and wh.company_id == company
        )
        if not warehouses or not product.is_storable:
            return 0.0
        # The stock API synchronizes standard stock.quant, so the native
        # free_qty computation also deducts Odoo reservations.
        return max(0.0, product.sudo().with_company(company).with_context(
            allowed_company_ids=[company.id],
            warehouse_id=sorted(warehouses.ids),
            location=False,
            strict=False,
        ).free_qty)

    def _get_product_available_qty(self, product, **kwargs):
        self.ensure_one()
        if not self._multi_stock_configured_warehouses():
            return super()._get_product_available_qty(product, **kwargs)
        return self._multi_stock_free_qty(product)
