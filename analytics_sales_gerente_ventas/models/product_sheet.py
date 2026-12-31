# -*- coding: utf-8 -*-
"""Ficha técnica compartida, independiente de las existencias por bodega."""
import hashlib
import logging
import re
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, MissingError, ValidationError

from . import catalog_local, catalog_web

_logger = logging.getLogger(__name__)


def _filter_sheet(payload, role):
    if role == 'supervisor' and payload['state'] == 'ready':
        sensitive = re.compile(r'\b(proveedor(?:es)?|supplier|vendor)\b', re.I)
        if sensitive.search(payload['description']):
            payload['description'] = ''
        payload['attributes'] = [[k, v] for k, v in payload['attributes']
                                 if not sensitive.search(k + ' ' + v)]
    return payload


class ProductSheet(models.Model):
    _name = 'analytics.sales.product.sheet'
    _description = 'Ficha de producto de Analytics Sales'
    _rec_name = 'product_code'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', index=True)
    product_code = fields.Char(required=True)
    source_key = fields.Char(required=True)
    description = fields.Text()
    attributes = fields.Json()
    photo = fields.Binary(attachment=True, prefetch=False)
    saved_at = fields.Datetime()
    retry_after = fields.Datetime()
    failed_source = fields.Char()

    _sql_constraints = [
        ('sheet_company_code_unique', 'unique(company_id,product_code)',
         'Ya existe una ficha de este producto en la compañía.'),
    ]

    def _payload(self, role):
        self.ensure_one()
        photo = self.with_context(bin_size=False, bin_size_photo=False).photo
        return _filter_sheet({
            'state': 'ready',
            'description': self.description or '',
            'attributes': self.attributes or [],
            'photo': photo.decode('ascii') if isinstance(photo, bytes) else photo or False,
        }, role)


class ProductSheetSettings(models.Model):
    _inherit = 'analytics.sales.settings'

    stock_web_enabled = fields.Boolean(string='Activar fichas de producto', default=False)
    stock_sheet_source = fields.Selection(
        [('odoo', 'Inventario de Odoo (SKU)'), ('web', 'Tienda web')],
        string='Origen de la ficha', required=True, default='web',
        help='En la misma base de datos, usa Inventario de Odoo para consultar la referencia interna al abrir la ficha.')
    stock_web_url = fields.Char(
        string='URL de la tienda', default='https://advance.com.ec/',
        help='Dominio de la tienda Odoo o URL de una ficha HTML o JSON que contenga {codigo}.')
    stock_image_url = fields.Char(
        string='URL de imagen alternativa',
        help='Opcional. Si la imagen viene de otra ruta, usa {codigo}. Para Advance, deja el campo vacío.')
    stock_test_code = fields.Char(string='Código para renovación manual')

    def _sheet_source_key(self):
        self.ensure_one()
        url = (self.stock_web_url or '').strip().rstrip('/')
        image_url = (self.stock_image_url or '').strip()
        return hashlib.sha256((url + '\n' + image_url).encode()).hexdigest()

    def _uses_web_catalog(self):
        self.ensure_one()
        return bool(self.stock_sheet_source == 'web' and self.stock_web_enabled and self.stock_web_url)

    @api.constrains('stock_sheet_source', 'stock_web_enabled', 'stock_web_url', 'stock_image_url')
    def _check_website(self):
        for rec in self:
            if rec.stock_sheet_source != 'web':
                continue
            try:
                if rec.stock_web_enabled or rec.stock_web_url:
                    catalog_web.source_url(rec.stock_web_url)
                if rec.stock_image_url:
                    catalog_web.render_url(rec.stock_image_url, 'SKU')
            except ValueError as error:
                raise ValidationError(_('Indica una tienda pública como https://advance.com.ec/ '
                                        'o una URL válida con {codigo}.')) from error

    def action_test_product_sheet(self):
        self.ensure_one()
        self.check_access('write')
        self._check_settings_company()
        if self.stock_sheet_source != 'web':
            raise ValidationError(_('En modo Inventario de Odoo se lee la ficha directamente al abrir el producto.'))
        if not self.stock_web_url or not (self.stock_test_code or '').strip():
            raise ValidationError(_('Indica la URL y un código de producto del inventario de esta compañía.'))
        code = self.stock_test_code.strip()
        info = self.env['analytics.sales.stock.report']._product_sheet(code, refresh=True)
        ok = info['state'] == 'ready'
        if ok:
            message = _('%(code)s · Imagen: %(photo)s · Descripción: %(text)s · Atributos: %(count)s',
                        code=code, photo=_('Sí') if info['photo'] else _('No'),
                        text=_('Sí') if info['description'] else _('No'), count=len(info['attributes']))
            if info.get('warning'):
                message += ' ' + info['warning']
        else:
            message = info.get('message') or _('Ya hay una consulta para ese código. Vuelve a abrir la ficha.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': _('Ficha guardada') if ok else _('No se actualizó la ficha'),
            'message': message, 'sticky': True,
            'type': 'success' if ok and not info.get('warning') else 'warning',
        }}


class ProductSheetReport(models.AbstractModel):
    _inherit = 'analytics.sales.stock.report'

    @api.model
    def _sheet_config(self):
        return self.env['analytics.sales.settings'].sudo().search(
            [('company_id', '=', self.env.company.id)], limit=1)

    @api.model
    def get_stock_dashboard(self):
        data = super().get_stock_dashboard()
        settings = self._sheet_config()
        # Ninguna foto ni URL viaja con los saldos.
        local = bool(settings and settings.stock_sheet_source == 'odoo')
        data['local_sheet'] = local
        data['web_detail'] = bool(settings and settings.stock_web_enabled and (local or settings.stock_web_url))
        return data

    @api.model
    def get_product_sheet(self, code):
        return self._product_sheet(code)

    @api.model
    def _product_sheet(self, code, refresh=False):
        role, domain = self._scope_domain()
        if refresh:
            self.env['analytics.sales.security'].check_admin()
        if not isinstance(code, str) or not code.strip() or len(code) > 256 or '\x00' in code:
            raise ValidationError(_('Código de producto inválido.'))
        code = code.strip()
        stock = self.env['analytics.sales.stock.move'].sudo()
        if not stock.search(domain + [('product_code', '=', code)], limit=1, order='id'):
            raise AccessError(_('Este código no está en el inventario autorizado de la compañía.'))
        settings = self._sheet_config()
        if not settings or not (settings.stock_web_enabled or refresh):
            return {'state': 'disabled'}
        if settings.stock_sheet_source == 'odoo':
            try:
                return _filter_sheet(catalog_local.read_sheet(self.env, code), role)
            except (AccessError, MissingError):
                return {'state': 'unavailable'}
        if settings.stock_sheet_source != 'web' or not settings.stock_web_url:
            return {'state': 'disabled'}
        return self._read_or_fetch_sheet(settings, code, role, refresh)

    @api.model
    def _read_or_fetch_sheet(self, settings, code, role, refresh=False):
        # El cron y el detalle interactivo usan la misma caché y el mismo bloqueo.
        # El cron no necesita leer ni enviar una segunda copia de la imagen.
        if settings.company_id != self.env.company or (role is None and not self.env.su):
            raise AccessError(_('Compañía o perfil no autorizado.'))
        if settings.stock_sheet_source != 'web':
            return {'state': 'disabled'}
        url = settings.stock_web_url.strip()
        image_url = (settings.stock_image_url or '').strip()
        source = settings._sheet_source_key()
        company_id = self.env.company.id
        cache = self.env['analytics.sales.product.sheet'].sudo()
        row = cache.search([('company_id', '=', company_id), ('product_code', '=', code)], limit=1)
        same = row and row.source_key == source
        saved = bool(same and row.saved_at)
        if row and not refresh:
            failed = row.failed_source == source
            wait = failed and row.retry_after and row.retry_after > fields.Datetime.now()
            if saved and (not failed or wait):
                return row._payload(role) if role else {'state': 'ready'}
            if wait:
                return {'state': 'unavailable'}

        # Ningún otro usuario inicia una segunda descarga en paralelo para este código.
        self.env.cr.execute("SELECT pg_try_advisory_xact_lock(%s, hashtext(%s))",
                            (company_id, 'analytics.sales.product.sheet/' + code))
        if not self.env.cr.fetchone()[0]:
            return {'state': 'busy'}
        try:
            result = catalog_web.fetch_sheet(url, image_url, code)
        except Exception as error:
            # El fallo se limita a la fuente externa. No registrar URL, texto remoto ni secretos.
            missing = isinstance(error, catalog_web.ProductNotFound)
            if not missing:
                _logger.warning('Ficha web no disponible, compañía %s, producto %s (%s)',
                                company_id, code, type(error).__name__)
            # Las referencias sin publicar no deben generar una búsqueda cada dos horas.
            delay = timedelta(days=7) if missing else timedelta(hours=2)
            vals = {'failed_source': source, 'retry_after': fields.Datetime.now() + delay}
            if row:
                # Una actualización forzada fallida no programa la descarga de una ficha completa.
                if not (saved and refresh and not row.failed_source):
                    row.write(vals)
            else:
                cache.create(dict(vals, product_code=code, company_id=company_id, source_key=source))
            if saved and not refresh:
                return row._payload(role) if role else {'state': 'ready'}
            message = str(error) if isinstance(error, catalog_web.CatalogError) else _(
                'No se pudo localizar una ficha válida. Revisa el código y la dirección de la tienda.')
            return {'state': 'unavailable', 'message': message} if refresh else {'state': 'unavailable'}

        vals = {'source_key': source, 'saved_at': fields.Datetime.now(),
                'retry_after': False, 'failed_source': False}
        if result.get('photo_failed') and not (saved and row.photo):
            vals.update(failed_source=source, retry_after=fields.Datetime.now() + timedelta(hours=2))
        for key in ('photo', 'description', 'attributes'):
            # Una actualización manual incompleta no borra los datos válidos de la misma fuente.
            if result.get(key) or not saved:
                vals[key] = result.get(key) or False
        if row:
            row.write(vals)
        else:
            row = cache.create(dict(vals, product_code=code, company_id=company_id))
        if not role:
            return {'state': 'ready'}
        payload = row._payload(role)
        if refresh and result.get('photo_failed'):
            payload['warning'] = _('La web no entregó una imagen válida.')
        return payload
