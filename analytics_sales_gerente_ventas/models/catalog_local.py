# -*- coding: utf-8 -*-
"""Ficha comercial de un SKU ya validado en el inventario autorizado."""
import base64
import binascii
import logging

from odoo.exceptions import AccessError, MissingError

from . import catalog_parser, catalog_web

_logger = logging.getLogger(__name__)


def _by_sku(env, model, code):
    pattern = code.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    catalog = env[model].with_context(
        bin_size=False, bin_size_image_1024=False, active_test=True, prefetch_fields=False,
    )
    records = catalog.search([
        ('active', '=', True),
        ('company_id', 'in', [False, env.company.id]),
        ('default_code', '=ilike', pattern),
    ], limit=2, order='id')
    if len(records) > 1:
        return None, 'ambiguous'
    if not records or (records.default_code or '').casefold() != code.casefold():
        return None, 'not_found'
    return records, None


class _SheetReader:
    def __init__(self, env, code):
        self.env = env
        self.code = code
        self.errors = set()

    def attempt(self, part, operation):
        try:
            with self.env.cr.savepoint():
                return operation()
        except AccessError:
            self.errors.add('forbidden')
            _logger.info('Ficha local: lectura denegada para %s, SKU %r, compañía %s, usuario %s',
                         part, self.code, self.env.company.id, self.env.uid)
        except MissingError:
            self.errors.add('missing')
        except Exception:
            self.errors.add('read_error')
            _logger.exception('Ficha local: fallo en %s, SKU %r, compañía %s', part, self.code, self.env.company.id)
        return None

    def field(self, record, name):
        if record and name in record._fields:
            return self.attempt(name, lambda: record[name])
        return None

    def description(self, template):
        for key in ('description_ecommerce', 'website_description', 'description_sale'):
            text = catalog_parser._text(self.field(template, key), 2400)
            if text:
                return text
        return ''

    def photo(self, variant, template):
        for record, fields in (
            (variant, ('image_variant_1024', 'image_1024')),
            (template, ('image_1024', 'image_512', 'image_1920')),
        ):
            for field in fields:
                image = self.field(record, field)
                if not image:
                    continue
                try:
                    return catalog_web.thumbnail(base64.b64decode(image))
                except (catalog_web.CatalogError, binascii.Error, TypeError, ValueError):
                    self.errors.add('invalid_photo')
        return False

    def _variant_values(self, variant):
        selected = {}
        for value in variant.product_template_attribute_value_ids:
            option = value.product_attribute_value_id
            attr = option.attribute_id
            selected.setdefault(attr.id, (attr.name, []))[1].append(option.name)
        return selected

    def attributes(self, variant, template):
        selected = self.attempt('valores de variante', lambda: self._variant_values(variant)) if variant else {}
        selected = selected or {}
        attributes = []
        single = self.field(template, 'product_variant_count') == 1
        for line in self.field(template, 'attribute_line_ids') or ():
            def read_line():
                attr = line.attribute_id
                if attr.id in selected:
                    return selected.pop(attr.id)
                if single or len(line.value_ids) == 1 or attr.create_variant == 'no_variant':
                    return attr.name, line.value_ids.mapped('name')
            pair = self.attempt('atributo de plantilla', read_line)
            if pair:
                attributes.append(pair)
        attributes.extend(selected.values())
        return catalog_parser._attrs(attributes)

    def error_state(self, default):
        for state in ('forbidden', 'read_error', 'missing', 'invalid_photo'):
            if state in self.errors:
                return {'state': state}
        return {'state': default}

    def read(self):
        code = self.code
        result = self.attempt('referencia de variante', lambda: _by_sku(self.env, 'product.product', code))
        variant, state = result or (None, 'read_error')
        if state == 'ambiguous':
            return {'state': state}
        template = self.field(variant, 'product_tmpl_id')
        if not template:
            result = self.attempt('referencia de plantilla', lambda: _by_sku(self.env, 'product.template', code))
            template, state = result or (None, 'read_error')
            if state == 'ambiguous':
                return {'state': state}
            if template and self.field(template, 'product_variant_count') != 1:
                return self.error_state('ambiguous')
        if not variant and not template:
            return self.error_state('not_found')

        photo = self.attempt('imagen', lambda: self.photo(variant, template))
        attributes = self.attempt('atributos', lambda: self.attributes(variant, template))
        description = self.attempt('descripción', lambda: self.description(template))
        if not (photo or attributes or description):
            return self.error_state('empty')
        return {
            'state': 'ready',
            'photo': photo or False,
            'attributes': attributes or [],
            'description': description or '',
        }


def read_sheet(env, code):
    return _SheetReader(env, code).read()
