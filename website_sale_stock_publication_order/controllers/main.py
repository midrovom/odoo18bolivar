from odoo.addons.website_sale_stock_order.controllers.main import (
    STOCK_SORT_DESC,
    WebsiteSaleStockOrder,
)


class WebsiteSaleStockPublicationOrder(WebsiteSaleStockOrder):
    def _shop_lookup_products(self, attrib_set, options, post, search, website):
        fuzzy_search_term, product_count, products = super()._shop_lookup_products(
            attrib_set, options, post, search, website,
        )

        selected_order = post.get('order') or website.shop_default_sort
        if selected_order == STOCK_SORT_DESC and products:
            # The parent already sorts the full catalog by descending free_qty.
            # Stable sorting by publication preserves that stock order inside
            # each group, before pagination, without another quant query.
            published_ids = set(products.with_context(
                website_id=website.id,
            ).filtered('website_published').ids)
            products = products.sorted(key=lambda product: product.id not in published_ids)

        return fuzzy_search_term, product_count, products
