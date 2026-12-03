from odoo.addons.website_sale_stock_order.controllers.main import (
    STOCK_SORT_DESC,
    WebsiteSaleStockOrder,
)


class WebsiteSaleStockPublicationOrder(WebsiteSaleStockOrder):
    def _shop_lookup_products(self, attrib_set, options, post, search, website):
        if isinstance(search, str) and search.strip():
            # The original stock module only ranks stock_desc/stock_asc.
            # During a text search, ask it for the unpaginated native matches
            # with a valid ORM order; perform the definitive ranking here.
            # Do not mutate post: filters, pager links and other UI logic stay.
            lookup_post = dict(post, order='website_sequence asc')
            lookup_website = website.with_context(ws_publication_stock_final_shop=True)
            fuzzy_term, count, products = super()._shop_lookup_products(
                attrib_set, options, lookup_post, search, lookup_website,
            )
            return fuzzy_term, count, website._ws_publication_stock_rank(products, 'shop')

        # Unchanged behavior from v18.0.1.3.0 for browsing without a search.
        fuzzy_term, count, products = super()._shop_lookup_products(
            attrib_set, options, post, search, website,
        )
        selected_order = post.get('order') or website.shop_default_sort
        if selected_order == STOCK_SORT_DESC and products:
            published_ids = set(products.with_context(
                website_id=website.id,
            ).filtered('website_published').ids)
            products = products.sorted(key=lambda product: product.id not in published_ids)
        return fuzzy_term, count, products
