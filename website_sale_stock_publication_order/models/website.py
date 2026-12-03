import logging
from collections import defaultdict

from odoo import models

_logger = logging.getLogger(__name__)
_PRODUCT_SEARCH_TYPES = ('products', 'products_only')
_SCOPE = 'ws_publication_stock_product_search'
_FINAL_SHOP = 'ws_publication_stock_final_shop'


class Website(models.Model):
    _inherit = 'website'

    def _ws_publication_stock_rank(self, products, origin):
        """Rank only existing matches, retaining their original access context."""
        self.ensure_one()
        if not products:
            _logger.info('NATIVE_STOCK_SEARCH v18.0.1.4.0 %s website=%s matches=0', origin, self.id)
            return products

        company = self.sudo().company_id
        warehouse = self.sudo().warehouse_id
        # Same native warehouse context used by website_sale_stock; restrict
        # company explicitly even if the current internal user has several.
        stock_products = products.sudo().with_context(
            allowed_company_ids=[company.id], website_id=self.id,
            warehouse_id=warehouse.id, location=False, lot_id=False,
            owner_id=False, package_id=False, from_date=False, to_date=False,
            active_test=True,
        ).with_company(company)
        # Native computed free_qty (on hand minus reserved), batched across
        # all active variants of the authorized template candidates.
        variants = stock_products.product_variant_ids
        qty = defaultdict(float)
        for row in variants.read(['product_tmpl_id', 'free_qty', 'is_storable']):
            if row['is_storable'] and row['product_tmpl_id']:
                qty[row['product_tmpl_id'][0]] += row['free_qty']

        published = set(products.with_context(website_id=self.id).filtered('website_published').ids)
        ranked = products.sorted(key=lambda p: (p.id not in published, -qty[p.id]))
        _logger.info(
            'NATIVE_STOCK_SEARCH v18.0.1.4.0 %s website=%s company=%s '
            'warehouse=%s matches=%s first10(id,free_qty,published)=%s',
            origin, self.id, company.id, warehouse.code or '(company)', len(ranked),
            [(p.id, qty[p.id], p.id in published) for p in ranked[:10]],
        )
        return ranked

    def _search_with_fuzzy(self, search_type, search, limit, order, options):
        # Scope by Odoo search type, not by a theme or HTTP URL. Normal catalog
        # browsing and the global mixed search retain the standard behavior.
        scoped = (
            len(self) == 1 and search_type in _PRODUCT_SEARCH_TYPES
            and isinstance(search, str) and bool(search.strip())
            and not self.env.context.get(_FINAL_SHOP)
        )
        website = self.with_context(**{_SCOPE: scoped})
        return super(Website, website)._search_with_fuzzy(
            search_type, search, limit, order, options,
        )

    def _search_exact(self, search_details, search, limit, order):
        if not self.env.context.get(_SCOPE) or len(self) != 1:
            return super()._search_exact(search_details, search, limit, order)

        # Preserve all native and third-party search domains, fuzzy behavior,
        # provider order, count and rendering. Remove only the product limit
        # until ranking is done, leaving other providers entirely unchanged.
        total_count, results = 0, []
        for detail in search_details:
            if detail['model'] != 'product.template':
                count, found = super()._search_exact([detail], search, limit, order)
            else:
                # Some providers append to base_domain in place.
                product_detail = dict(detail, base_domain=list(detail['base_domain']))
                count, found = super()._search_exact([product_detail], search, None, order)
                for item in found:
                    ranked = self._ws_publication_stock_rank(item['results'], 'autocomplete' if limit else 'search')
                    item['results'] = ranked[:limit] if limit else ranked
            total_count += count
            results.extend(found)
        return total_count, results
