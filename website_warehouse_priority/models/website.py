from odoo import models
from odoo.osv import expression


class Website(models.Model):
    _inherit = 'website'

    def _wwp_records(self):
        self.ensure_one()
        return self.env['website.warehouse.priority'].sudo().get_warehouses_for_website(self.id)

    def sale_product_domain(self):
        domain = super().sale_product_domain()
        website = self or self.get_current_website()
        records = website._wwp_records()
        if records:
            domain = expression.AND([domain, [('id', 'in', records._catalog_product_ids())]])
        return domain

    def _get_product_available_qty(self, product, **kwargs):
        self.ensure_one()
        records = self._wwp_records()
        if records:
            return sum(records._stock_map(product).values())
        return super()._get_product_available_qty(product, **kwargs)
