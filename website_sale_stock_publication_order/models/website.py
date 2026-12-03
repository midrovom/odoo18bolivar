from odoo import models


class Website(models.Model):
    _inherit = 'website'

    def _search_get_details(self, search_type, order, options):
        details = super()._search_get_details(search_type, order, options)
        if search_type in ('products', 'products_only'):
            # Internal metadata, not a client-controlled search option.
            details = [
                dict(detail, stock_publication_search_website_id=self.id)
                if detail['model'] == 'product.template' else detail
                for detail in details
            ]
        return details

    def _search_exact(self, search_details, search, limit, order):
        count, results = super()._search_exact(search_details, search, limit, order)
        if limit and any(detail.get('stock_publication_search_website_id') for detail in results):
            # 'products' also searches categories. Keep their suggestions, but
            # let matching products occupy the first slots of the dropdown.
            results = sorted(results, key=lambda detail: not bool(
                detail.get('stock_publication_search_website_id')))
        return count, results
