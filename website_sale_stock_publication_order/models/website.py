import logging

from odoo import models

_logger = logging.getLogger(__name__)


class Website(models.Model):
    _inherit = 'website'

    def _search_with_fuzzy(self, search_type, search, limit, order, options):
        # Both standard autocomplete and Theme Prime's dr_search use this
        # entry point. Scope the change to limited product searches only.
        if search_type in ('products', 'products_only') and limit and limit > 0:
            self = self.with_context(stock_publication_rank_autocomplete=True)
        return super(Website, self)._search_with_fuzzy(
            search_type, search, limit, order, options,
        )

    def _search_exact(self, search_details, search, limit, order):
        if not (self.env.context.get('stock_publication_rank_autocomplete')
                and limit and limit > 0):
            return super()._search_exact(search_details, search, limit, order)

        # Keep the original matching pipeline, including Theme Prime's
        # dr_search_domain fallback. Only the product query is unbounded.
        # The final sort happens AFTER all product model overrides return.
        total_count = 0
        results = []
        for detail in search_details:
            detail = dict(detail, base_domain=list(detail['base_domain']))
            is_product = detail['model'] == 'product.template'
            count, found = super()._search_exact(
                [detail], search, None if is_product else limit, order,
            )
            total_count += count
            for result in found:
                if result['model'] == 'product.template':
                    products = result['results']
                    ranked = products._stock_publication_sort_search(self) if products else products
                    result['results'] = ranked[:limit]
                    _logger.debug(
                        'Stock publication autocomplete: website=%s matches=%s limit=%s shown=%s',
                        self.id, len(products), limit, len(result['results']),
                    )
                results.append(result)
        # The native 'products' type may also return categories. Product
        # suggestions take the first slots; remaining slots stay available.
        results.sort(key=lambda detail: detail['model'] != 'product.template')
        return total_count, results
