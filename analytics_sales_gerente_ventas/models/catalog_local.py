# -*- coding: utf-8 -*-
"""Lectura de la ficha comercial de la variante identificada por su referencia interna."""
import base64
import binascii

from . import catalog_parser, catalog_web


def _description(template):
    for field in ('description_ecommerce', 'website_description', 'description_sale'):
        if field in template._fields:
            text = catalog_parser._text(template[field], 2400)
            if text:
                return text
    return ''


def _attributes(product):
    selected = {}
    for value in product.product_template_attribute_value_ids:
        selected.setdefault(value.attribute_id.id, []).append(value.product_attribute_value_id.name)
    attributes = []
    for line in product.product_tmpl_id.attribute_line_ids:
        attribute = line.attribute_id
        values = selected.get(attribute.id)
        if not values and (attribute.create_variant == 'no_variant' or len(line.value_ids) == 1):
            values = line.value_ids.mapped('name')
        if values:
            attributes.append((attribute.name, values))
    return catalog_parser._attrs(attributes)


def _photo(product):
    image = product.image_1024 or product.product_tmpl_id.image_1024
    if not image:
        return False
    try:
        return catalog_web.thumbnail(base64.b64decode(image))
    except (catalog_web.CatalogError, binascii.Error, ValueError, TypeError):
        return False


def read_sheet(env, code):
    # getstockmov normaliza a mayúsculas. Los signos de la referencia son literales.
    pattern = code.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    products = env['product.product'].with_context(
        bin_size=False, bin_size_image_1024=False, active_test=True,
    ).search([
        ('active', '=', True),
        ('company_id', 'in', [False, env.company.id]),
        ('default_code', '=ilike', pattern),
    ], limit=2, order='id')
    if len(products) > 1:
        return {'state': 'ambiguous'}
    if not products or (products.default_code or '').casefold() != code.casefold():
        return {'state': 'not_found'}
    return {
        'state': 'ready',
        'photo': _photo(products),
        'attributes': _attributes(products),
        'description': _description(products.product_tmpl_id),
    }
