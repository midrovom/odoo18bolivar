# -*- coding: utf-8 -*-
"""Lectura bajo demanda de una ficha pública. No usa cookies ni datos de sesión."""
import base64
from http.client import HTTPConnection, HTTPException
from io import BytesIO
import ipaddress
import socket
import ssl
import time
from urllib.parse import quote, urljoin, urlsplit

from PIL import Image, ImageOps

from .catalog_parser import parse_sheet, shop_link


PAGE_LIMIT = 2 * 1024 * 1024
IMAGE_LIMIT = 5 * 1024 * 1024
MAX_PIXELS = 16000000


class CatalogError(ValueError):
    """Fallo previsto sin incluir la URL ni el contenido remoto en el mensaje."""


class ProductNotFound(CatalogError):
    """Sin coincidencia exacta en la tienda. Volver a buscar con menor frecuencia."""


def _public_ip(addr):
    ip = ipaddress.ip_address(addr)
    if getattr(ip, 'ipv4_mapped', None):
        ip = ip.ipv4_mapped
    if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
            or ip.is_link_local or ip.is_unspecified or ip.is_private):
        raise CatalogError('Se requiere una dirección pública.')
    if ip.version == 6 and (ip.sixtofour or ip.teredo or ip in ipaddress.ip_network('64:ff9b::/96')):
        raise CatalogError('Dirección de red no admitida.')
    return str(ip)


def _split(url):
    if not url or len(url) > 4096 or '\\' in url or any(ord(c) < 32 for c in url):
        raise CatalogError('La URL de la ficha no es válida.')
    parts = urlsplit(url)
    host = (parts.hostname or '').rstrip('.').lower()
    if (parts.scheme not in ('http', 'https') or not host or parts.username is not None
            or parts.password is not None or parts.port == 0 or any(c in host for c in '%{}')
            or any(c.isspace() for c in host) or host == 'localhost' or host.endswith('.localhost')):
        raise CatalogError('Indique una URL web pública sin credenciales.')
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if '.' not in host:
            raise CatalogError('Indique el dominio completo de la web.')
    else:
        _public_ip(str(ip))
    return parts


def source_url(source):
    """Aceptar directamente el dominio de la tienda o una plantilla de URL por código."""
    source = (source or '').strip()
    parts = _split(source)
    if parts.path.rstrip('/') in ('', '/shop') and not parts.query and not parts.fragment:
        return '%s://%s/shop?search={codigo}' % (parts.scheme, parts.netloc), True
    render_url(source, 'SKU')
    return source, parts.path.rstrip('/') == '/shop' and 'search={codigo}' in parts.query


def render_url(template, code):
    template = (template or '').strip()
    if (not template or '{codigo}' not in template or '{' in template.replace('{codigo}', '')
            or '}' in template.replace('{codigo}', '') or '{codigo}' in urlsplit(template).netloc
            or '{codigo}' in urlsplit(template).fragment or code in ('.', '..')):
        raise CatalogError('Incluya {codigo} en la ruta o en los parámetros de la URL.')
    url = template.replace('{codigo}', quote(code, safe=''))
    _split(url)
    return url


def _timeout(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise CatalogError('La web tardó demasiado en responder.')
    return min(6, left)


def _connect(host, port, https, deadline):
    # Resolver una vez. La conexión usa la IP comprobada y TLS verifica el nombre original.
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    targets = [(af, proto, _public_ip(addr[0])) for af, _, proto, _, addr in answers]
    for af, proto, ip in sorted(targets, key=lambda entry: entry[0] != socket.AF_INET)[:3]:
        sock = socket.socket(af, socket.SOCK_STREAM, proto)
        try:
            sock.settimeout(_timeout(deadline))
            sock.connect((ip, port))
            if https:
                sock.settimeout(_timeout(deadline))
                return ssl.create_default_context().wrap_socket(sock, server_hostname=host)
            return sock
        except (OSError, ValueError):
            sock.close()
    raise CatalogError('No se pudo conectar con la web del producto.')


def download(url, limit, deadline):
    for _hop in range(4):
        parts = _split(url)
        secure = parts.scheme == 'https'
        host = parts.hostname.encode('idna').decode()
        port = parts.port or (443 if secure else 80)
        host_header = ('[%s]' % host) if ':' in host else host
        if parts.port:
            host_header += ':%d' % port
        path = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
        if parts.query:
            path += '?' + quote(parts.query, safe="/%:@!$&'()*+,;=-._~?[]")
        sock = _connect(host, port, secure, deadline)
        conn = HTTPConnection(host, port)
        conn.sock = sock
        try:
            conn.request('GET', path, headers={
                'Host': host_header, 'Connection': 'close', 'Accept-Encoding': 'identity',
                'User-Agent': 'AnalyticsSales/18 ProductDetail',
                'Accept': 'application/json, text/html, image/*',
            })
            sock.settimeout(_timeout(deadline))
            with conn.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308) and response.getheader('Location'):
                    url = urljoin(url, response.getheader('Location'))
                    if secure and _split(url).scheme != 'https':
                        raise CatalogError('La redirección no conserva HTTPS.')
                    continue
                if response.status != 200:
                    raise CatalogError('La web respondió con el estado HTTP %d.' % response.status)
                if (response.getheader('Content-Encoding', 'identity').lower() != 'identity'
                        or int(response.getheader('Content-Length') or 0) > limit):
                    raise CatalogError('Respuesta demasiado grande o con codificación no admitida.')
                body = bytearray()
                while len(body) <= limit:
                    if response.isclosed():
                        return bytes(body), response.headers.get_content_type(), url
                    sock.settimeout(_timeout(deadline))
                    block = response.read1(min(65536, limit + 1 - len(body)))
                    if not block:
                        return bytes(body), response.headers.get_content_type(), url
                    body.extend(block)
                raise CatalogError('La respuesta supera el tamaño permitido.')
        finally:
            conn.close()
            sock.close()
    raise CatalogError('Demasiadas redirecciones.')


def thumbnail(raw):
    if not raw or len(raw) > IMAGE_LIMIT:
        raise CatalogError('La imagen supera los 5 MB o está vacía.')
    try:
        with Image.open(BytesIO(raw), formats=['JPEG', 'PNG', 'WEBP', 'GIF']) as source:
            if source.width * source.height > MAX_PIXELS:
                raise CatalogError('La imagen es demasiado grande.')
            source.thumbnail((640, 640), Image.Resampling.LANCZOS if hasattr(Image, 'Resampling') else Image.LANCZOS)
            image = ImageOps.exif_transpose(source).convert('RGBA')
            canvas = Image.new('RGB', image.size, 'white')
            canvas.paste(image, mask=image.getchannel('A'))
            data = BytesIO()
            canvas.save(data, format='JPEG', quality=83, optimize=True)
            return base64.b64encode(data.getvalue()).decode('ascii')
    except (Image.DecompressionBombError, SyntaxError, OSError, ValueError) as exc:
        raise CatalogError('No se pudo interpretar la imagen de la ficha.') from exc


def _photo(ref, base, deadline):
    if ref.startswith('data:image/') and ';base64,' in ref:
        data = base64.b64decode(ref.split(';base64,', 1)[1], validate=True)
    else:
        data, _, _ = download(urljoin(base, ref), IMAGE_LIMIT, deadline)
    return thumbnail(data)


def fetch_sheet(template, image_template, code):
    deadline = time.monotonic() + 16
    sheet = {'description': '', 'attributes': [], 'photo': False}
    base = ''
    ref = ''
    if template:
        url, shop = source_url(template)
        raw, mime, base = download(render_url(url, code), PAGE_LIMIT, deadline)
        if shop:
            link = shop_link(raw, base, code)
            if not link:
                raise ProductNotFound('No se encontró una referencia exacta y única en la tienda.')
            raw, mime, base = download(link, PAGE_LIMIT, deadline)
            if urlsplit(base).path.rstrip('/') != urlsplit(link).path.rstrip('/'):
                raise CatalogError('La tienda cambió el destino de la ficha.')

        if mime.startswith('image/'):
            sheet['photo'] = thumbnail(raw)
        else:
            details = parse_sheet(raw, mime, code)
            ref = details.pop('image', '')
            sheet.update(details)
    if image_template:
        ref = render_url(image_template, code)
    if ref:
        try:
            sheet['photo'] = _photo(ref, base, deadline)
        except (OSError, HTTPException, ValueError) as exc:
            if not sheet['attributes'] and not sheet['description']:
                raise CatalogError('No se pudo descargar la imagen del producto.') from exc
            sheet['photo_failed'] = True
    if not any(sheet.values()):
        raise CatalogError('La fuente no devolvió una ficha reconocible para ese código.')
    return sheet
