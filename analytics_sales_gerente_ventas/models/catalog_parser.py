# -*- coding: utf-8 -*-
"""Extrae únicamente texto y una referencia de imagen. Nunca devuelve HTML al cliente."""
import json
import re
import unicodedata
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from lxml import etree, html


def _key(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).lower()) if c.isalnum())


def _get(item, *names):
    if not isinstance(item, dict):
        return None
    by_key = {_key(k): v for k, v in item.items()}
    return next((by_key[_key(k)] for k in names if by_key.get(_key(k)) not in (None, '')), None)


def _text(value, limit=240):
    if isinstance(value, (list, tuple)):
        value = ', '.join(filter(None, (_text(v, limit) for v in value[:16])))
    if isinstance(value, dict):
        value = _get(value, 'name', 'nombre', 'value', 'valor', 'text')
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ''
    text = str(value)[:12000]
    if '<' in text or '&' in text:
        try:
            node = html.fragment_fromstring(text, create_parent='div')
            for child in node.xpath('.//script|.//style|.//noscript|.//iframe'):
                child.drop_tree()
            text = ' '.join(node.itertext())
        except (ValueError, etree.LxmlError):
            return ''
    return ' '.join(text.replace('\x00', '').split())[:limit]


def _image(value):
    if isinstance(value, list):
        return next(filter(None, (_image(it) for it in value[:6])), '')
    if isinstance(value, dict):
        value = _get(value, 'url', 'contentUrl', 'src', 'imagen')
    return value.strip() if isinstance(value, str) else ''


def _attrs(raw):
    result, keys = [], set()

    def add(label, value):
        label, value = _text(label, 60), _text(value)
        key = _key(label)
        if (not key or not value or key in keys or len(result) >= 32 or
                any(k in key for k in ('proveedor', 'supplier', 'vendor', 'costo', 'coste', 'precio'))):
            return
        result.append([label, value])
        keys.add(key)

    if isinstance(raw, dict):
        if _get(raw, 'nombre', 'name', 'atributo') and _get(raw, 'value', 'valor'):
            raw = [raw]
        else:
            for k, v in list(raw.items())[:64]:
                add(k, v)
    if isinstance(raw, list):
        for attr in raw[:64]:
            if isinstance(attr, dict):
                name = _get(attr, 'atributo', 'nombre', 'name', 'attribute', 'label', 'key')
                val = _get(attr, 'valor', 'valores', 'value', 'values', 'options', 'opciones', 'texto')
                unit = _text(_get(attr, 'unitText', 'unidad'))
                if unit and _text(val):
                    val = _text(val) + ' ' + unit
                add(name, val)
            elif isinstance(attr, (list, tuple)) and len(attr) == 2:
                add(*attr)
            elif isinstance(attr, str) and ':' in attr:
                add(*attr.split(':', 1))
    return result


def _json_items(obj, depth=0, products_only=False):
    if depth > 5:
        return
    if isinstance(obj, list):
        for item in obj[:100]:
            yield from _json_items(item, depth + 1, products_only)
    if not isinstance(obj, dict):
        return
    types = obj.get('@type', [])
    if not isinstance(types, list):
        types = [types]
    if any(str(t).rsplit('/', 1)[-1].lower() == 'product' for t in types):
        yield obj
        return
    nested = False
    for name in ('data', 'result', 'results', 'producto', 'product', 'products', 'productos', '@graph', 'mainEntity'):
        item = _get(obj, name)
        if isinstance(item, (dict, list)):
            nested = True
            yield from _json_items(item, depth + 1, products_only)
    if not nested and not products_only:
        yield obj


def _choose(items, code):
    matches, unknown = [], []
    for item in items:
        sku = _get(item, 'sku', 'codigo', 'default_code', 'product_code', 'referencia', 'codigoProducto', 'producto')
        if not sku:
            unknown.append(item)
        elif str(sku).strip().casefold() == code.casefold():
            matches.append(item)
    if matches:
        return matches[0]
    if len(items) == 1 and unknown:
        return unknown[0]
    if items:
        raise ValueError('El código de la fuente no coincide o es ambiguo.')
    return {}


def _from_record(product):
    description = _get(product, 'descripcion', 'description', 'description_sale', 'website_description',
                       'short_description', 'detalle')
    ref = _get(product, 'imagen', 'image', 'image_url', 'urlImagen', 'images', 'imagenes', 'foto', 'thumbnail')
    if not ref:
        data = _get(product, 'image_1920', 'image_1024', 'imagen_base64', 'image_base64')
        if isinstance(data, str):
            ref = 'data:image/jpeg;base64,' + data.strip()
    props = _attrs(_get(product, 'atributos', 'attributes', 'additionalProperty', 'especificaciones',
                        'specifications', 'caracteristicas', 'properties'))
    for key, label in (('color', 'Color'), ('material', 'Material'), ('size', 'Tamaño'), ('model', 'Modelo'),
                       ('weight', 'Peso'), ('talla', 'Talla'), ('modelo', 'Modelo')):
        props.append((label, _get(product, key)))
    return {'description': _text(description, 2400), 'image': _image(ref), 'attributes': _attrs(props)}


def _first(root, *paths):
    for path in paths:
        for result in root.xpath(path):
            value = result if isinstance(result, str) else ' '.join(result.itertext())
            if value.strip():
                return value.strip()
    return ''


def parse_sheet(data, mime, code):
    if 'json' in mime or data.lstrip().startswith((b'{', b'[')):
        payload = json.loads(data)
        if isinstance(payload, dict) and payload.get('success') is False:
            raise ValueError('Respuesta sin producto.')
        return _from_record(_choose(list(_json_items(payload)), code))

    try:
        raw = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        raw = data
    root = html.fromstring(raw, parser=html.HTMLParser(no_network=True, recover=True))
    products = []
    for script in root.xpath('//script[contains(@type,"ld+json")]/text()')[:25]:
        try:
            products.extend(_json_items(json.loads(script), products_only=True))
        except (ValueError, RecursionError):
            continue
    sheet = _from_record(_choose(products, code))
    photo = _first(root, '//img[contains(@class,"product_detail_img")]/@src')
    embedded = re.search(r'/\[([^\]]+)\]', unquote(photo))
    if embedded and embedded.group(1).strip().casefold() != code.casefold():
        raise ValueError('La foto pertenece a otro código.')
    sku = _first(root, '//*[@itemprop="sku"]/@content', '//*[@itemprop="sku"]')
    if not products and sku and sku.casefold() != code.casefold():
        raise ValueError('La página corresponde a otro producto.')
    if not products and not sku and root.xpath('//*[@id="products_grid"]|//*[@class="products o_wsale_products_grid"]'):
        raise ValueError('Se necesita una ficha, no un listado.')
    for child in root.xpath('//script|//style|//noscript|//iframe'):
        child.drop_tree()
    if not sheet['description']:
        sheet['description'] = _text(_first(
            root, '//*[@id="collapseDescription"]', '//*[@itemprop="description"]/@content', '//*[@itemprop="description"]',
            '//*[@id="product_full_description"]', '//*[@id="product_description"]',
            '//*[contains(@class,"woocommerce-product-details__short-description")]',
            '//meta[@property="og:description"]/@content', '//meta[@name="description"]/@content'), 2400)
    # Advance incluye miniaturas de otros productos y una barra móvil. Usar la imagen principal.
    main = _first(root, '//img[contains(@class,"product_detail_img")]/@data-src',
                  '//img[contains(@class,"product_detail_img")]/@src')
    sheet['image'] = main or sheet['image'] or _first(
        root, '//*[@itemprop="image"]/@content', '//*[@itemprop="image"]/@href',
        '//span[@itemprop="image"]', '//meta[@property="og:image:secure_url"]/@content',
        '//meta[@property="og:image"]/@content', '//img[@itemprop="image"]/@data-src',
        '//img[@itemprop="image"]/@src', '//*[@id="product_detail"]//img/@src',
        '//meta[@name="twitter:image"]/@content')
    props = sheet['attributes']
    rows = root.xpath('//*[@id="product_specifications"]//tr') or root.xpath('''//table[contains(@class,"attribute") or contains(@id,"spec")
                    or contains(@class,"spec") or contains(@id,"attribute") or contains(@id,"caracter")]/descendant::tr
                    | //*[@id="product_specifications" or @id="product_details"]//tr''')
    for row in rows[:64]:
        cells = row.xpath('./th|./td')
        if len(cells) == 2 and cells[1].tag == 'td':
            props.append(tuple(' '.join(cell.itertext()) for cell in cells))
    for term in root.xpath('//dl/dt')[:32]:
        val = term.getnext()
        if val is not None and val.tag == 'dd':
            props.append((' '.join(term.itertext()), ' '.join(val.itertext())))
    sheet['attributes'] = _attrs(props)
    return sheet


def shop_link(data, base, code):
    """Las tarjetas de Advance comienzan por la referencia interna en la URL."""
    site = urlsplit(base)
    root = html.fromstring(data, parser=html.HTMLParser(no_network=True, recover=True))
    ascii_code = unicodedata.normalize('NFKD', code).encode('ascii', 'ignore').decode().lower()
    token = re.sub('[^a-z0-9]+', '-', ascii_code).strip('-')
    if not token:
        return ''
    paths = set()
    for href in root.xpath('//*[@id="products_grid"]//a/@href'):
        target = urlsplit(urljoin(base, href))
        if (site.scheme, site.netloc) != (target.scheme, target.netloc):
            continue
        name = unquote(target.path.rstrip('/').rsplit('/', 1)[-1]).lower()
        if ('/shop/' in target.path and re.search(r'-[0-9]+$', name)
                and (name.startswith(token + '-') or name.startswith(ascii_code + '-'))):
            paths.add(urlunsplit((site.scheme, site.netloc, target.path, '', '')))
    return paths.pop() if len(paths) == 1 else ''
