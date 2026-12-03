import logging
from collections import defaultdict

from odoo import api, models
from odoo.http import request
from odoo.tools.float_utils import float_round


_logger = logging.getLogger(__name__)


class ProductTemplate(models.Model):
    _inherit = 'product.template'


    @api.model
    def _search_fetch(self, search_detail, search, limit, order):
        # Only product suggestions in the two autocomplete endpoints.
        # Never change /shop, fuzzy-word probes (order=None), or other searches.
        website = getattr(request, 'website', None) if request else None
        path = request.httprequest.path.rstrip('/') if website else ''
        if (
            not website or not limit or limit < 0 or not order
            or not path.endswith(('/website/dr_search', '/website/snippet/autocomplete'))
        ):
            return super()._search_fetch(search_detail, search, limit, order)

        # Theme Prime already depends on its common theme module. Stock is
        # provided by the site's installed inventory integration; do not add
        # a second direct dependency or fail on sites without inventory.
        if (
            'stock.quant' not in self.env
            or 'warehouse_id' not in website._fields
            or not hasattr(self.env['product.product'], '_get_domain_locations')
        ):
            return super()._search_fetch(search_detail, search, limit, order)

        # Preserve Theme Prime's domain (including dr_search_domain fallback),
        # native access rules, and search terms. Fetch once, then rank BEFORE
        # the limit. All other models, mappings, and rendering stay untouched.
        products, count = super()._search_fetch(search_detail, search, None, order)
        if not products:
            return products, count
        products = products._theme_stock_publication_rank(website)
        _logger.debug(
            'Theme stock search: website=%s matched=%s displayed=%s',
            website.id, len(products), min(len(products), limit),
        )
        return products[:limit], count

    def _theme_stock_publication_rank(self, website):
        company = website.company_id
        stock_context = dict(
            allowed_company_ids=[company.id],
            warehouse_id=website.sudo().warehouse_id.id,
            location=False,
            strict=False,
        )
        # Elevate only inventory reads, never the search for website products.
        variants = self.env['product.product'].sudo().with_context(**stock_context).with_company(company)
        quants = self.env['stock.quant'].sudo().with_context(**stock_context).with_company(company)
        location_domain, _in_domain, _out_domain = variants._get_domain_locations()
        quantities = quants._read_group(
            domain=[
                ('company_id', '=', company.id),
                ('product_id.product_tmpl_id', 'in', self.ids),
                ('product_id.active', '=', True),
                ('location_id.usage', '=', 'internal'),
            ] + location_domain,
            groupby=['product_id'],
            aggregates=['quantity:sum', 'reserved_quantity:sum'],
        )
        qty_by_template = defaultdict(float)
        for variant, quantity, reserved_quantity in quantities:
            if variant.is_storable:
                qty_by_template[variant.product_tmpl_id.id] += float_round(
                    (quantity or 0.0) - (reserved_quantity or 0.0),
                    precision_rounding=variant.uom_id.rounding,
                )

        published_ids = set(self.with_context(website_id=website.id).filtered('website_published').ids)
        # Stable sort: publication first, free stock descending second,
        # original Odoo order for equal quantities.
        return self.sorted(key=lambda product: (
            product.id not in published_ids,
            -qty_by_template[product.id],
        ))
