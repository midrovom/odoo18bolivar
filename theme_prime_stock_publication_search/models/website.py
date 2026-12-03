import logging
import re

from odoo import models
from odoo.http import request


_logger = logging.getLogger(__name__)
_AUTOCOMPLETE_ROUTES = ('/website/dr_search', '/website/snippet/autocomplete')
_SHOP_ROUTE = re.compile(r'(?:^|/)shop(?:/category/[^/]+)?(?:/page/\d+)?$')


class Website(models.Model):
    _inherit = 'website'

    def _search_exact(self, search_details, search, limit, order):
        """Rank product matches before autocomplete limit or shop pagination.

        Keep the theme's search domains, fuzzy matching, and access rules.
        For normal shop browsing (no search text), delegate unchanged.
        """
        path = request.httprequest.path.rstrip('/') if request else ''
        autocomplete = path.endswith(_AUTOCOMPLETE_ROUTES) and limit and limit > 0
        shop_search = (
            limit is None
            and bool(search and search.strip())
            and bool(_SHOP_ROUTE.search(path))
        )
        if not (
            (autocomplete or shop_search)
            and len(self) == 1
            and any(d['model'] == 'product.template' for d in search_details)
        ):
            return super()._search_exact(search_details, search, limit, order)

        total_count = 0
        results = []
        for detail in search_details:
            if detail['model'] != 'product.template':
                # Keep category and other provider order, limit and rendering.
                count, found = super()._search_exact([detail], search, limit, order)
            else:
                # Theme Prime appends its fallback domain in place. Copy the
                # domain list so the original definition is not mutated.
                product_detail = dict(detail, base_domain=list(detail['base_domain']))
                count, found = super()._search_exact([product_detail], search, None, order)
                for result in found:
                    products = result['results']
                    result['results'] = self._prime_rank_search_products(products, limit, path)
            total_count += count
            results.extend(found)
        return total_count, results

    def _prime_rank_search_products(self, products, limit, path):
        self.ensure_one()
        if not products:
            _logger.info('PRIME_STOCK_SEARCH v18.0.1.4.0 website=%s route=%s matches=0', self.id, path)
            return products

        # Only elevate the stock read on the already-authorized candidates.
        # Use Droggol's actual stock helper, shared by its dr_free_qty field
        # and its out-of-stock label. It sums native free_qty over variants.
        company = self.sudo().company_id
        warehouse = self.sudo().warehouse_id
        stock_products = products.sudo().with_context(
            allowed_company_ids=[company.id],
            website_id=self.id,
            warehouse_id=warehouse.id,
            location=False,
            lot_id=False,
            owner_id=False,
            package_id=False,
            from_date=False,
            to_date=False,
        ).with_company(company)
        quantities = stock_products._compute_dr_free_qty_quantities_dict()
        published_ids = set(products.with_context(website_id=self.id).filtered('website_published').ids)

        def rank(product):
            return (product.id not in published_ids, -quantities[product.id]['free_qty'])

        # Return the original (non-sudo) recordset, not the stock-read one.
        ranked = products.sorted(key=rank)
        selected = ranked if limit is None else ranked[:limit]
        # Avoid logging a potentially very large complete shop result set.
        sample = selected[:10]
        _logger.info(
            'PRIME_STOCK_SEARCH v18.0.1.4.0 website=%s company=%s warehouse=%s '
            'route=%s matches=%s limit=%s returned=%s first10(id,free_qty,published)=%s',
            self.id, company.id, warehouse.code or '(all company warehouses)',
            path, len(products), limit, len(selected),
            [(p.id, quantities[p.id]['free_qty'], p.id in published_ids) for p in sample],
        )
        return selected
