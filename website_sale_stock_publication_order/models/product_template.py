from collections import defaultdict

from odoo import api, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    @api.model
    def _search_fetch(self, search_detail, search, limit, order):
        website_id = search_detail.get('stock_publication_search_website_id')
        if not website_id or not limit or limit < 0:
            # /shop already gets the complete result set and is sorted by
            # the existing controller. Global searches keep native behavior.
            return super()._search_fetch(search_detail, search, limit, order)

        # Preserve Odoo's domain, text matching, permissions and tie-breaker.
        # Do not apply the dropdown limit before ranking all matches.
        products, count = super()._search_fetch(search_detail, search, None, order)
        if not products:
            return products, count

        website = self.env['website'].browse(website_id)
        products = products._stock_publication_sort_search(website)
        return products[:limit], count

    def _stock_publication_sort_search(self, website):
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
            ] + location_domain,
            groupby=['product_id'],
            aggregates=['quantity:sum', 'reserved_quantity:sum'],
        )
        qty_by_template = defaultdict(float)
        for variant, quantity, reserved_quantity in quantities:
            if variant.is_storable:
                qty_by_template[variant.product_tmpl_id.id] += (quantity or 0.0) - (reserved_quantity or 0.0)

        published_ids = set(self.with_context(website_id=website.id).filtered('website_published').ids)
        # Stable sort: publication first, free stock descending second,
        # original Odoo order for equal quantities.
        return self.sorted(key=lambda product: (
            product.id not in published_ids,
            -qty_by_template[product.id],
        ))
