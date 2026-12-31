# -*- coding: utf-8 -*-
"""Normalizador puro del endpoint getstockmov (sin dependencias de Odoo)."""
import datetime as dt
import re
from decimal import Decimal, InvalidOperation

MONTHS = {
    'jan': 1, 'ene': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'abr': 4,
    'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'ago': 8,
    'sep': 9, 'sept': 9, 'set': 9, 'oct': 10, 'nov': 11,
    'dec': 12, 'dic': 12,
}


def _decimal(value, field, index):
    if isinstance(value, bool) or value is None or str(value).strip() == '':
        raise ValueError('Fila %s: %s es obligatorio.' % (index, field))
    try:
        result = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError('Fila %s: %s no es numérico.' % (index, field))
    if not result.is_finite() or abs(result) >= Decimal('1000000000000'):
        raise ValueError('Fila %s: %s está fuera de rango.' % (index, field))
    return result


def _date(value, index):
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    raw = str(value if value is not None else '').strip()
    # La API getstockmov puede devolver Fecha=null para artículos sin
    # movimientos reportados (en el JSON real también Dias=0, Frecuencia=0
    # e Ingresos=null). Se conserva el artículo y se muestra como sin fecha;
    # nunca se inventa el último movimiento utilizando Dias o la fecha actual.
    if not raw:
        return False
    match = re.match(r'^([A-Za-zÁÉÍÓÚáéíóú]{3,5})\s+(\d{1,2})\s+(\d{4})(?:\s|$)', raw)
    if match:
        key = match.group(1).lower()[:3]
        month = MONTHS.get(key)
        if month:
            try:
                return dt.date(int(match.group(3)), month, int(match.group(2))).isoformat()
            except ValueError:
                pass
    for pattern in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
        try:
            return dt.datetime.strptime(raw[:10], pattern).date().isoformat()
        except ValueError:
            pass
    raise ValueError('Fila %s: Fecha inválida: %s.' % (index, raw[:30]))


def normalize_stock(row, index):
    if not isinstance(row, dict):
        raise ValueError('Fila %s: se esperaba un objeto JSON.' % index)
    # Solo se leen los campos habilitados. Se omiten Costo y el código Linea. Para la agrupación se usa nLinea.
    normalized = {str(key).strip().casefold(): value for key, value in row.items()}

    def txt(key):
        return str(normalized.get(key, '') or '').strip()

    code = txt('producto').upper()
    warehouse = txt('bodega').upper()
    if not code or not warehouse:
        raise ValueError('Fila %s: producto y Bodega son obligatorios.' % index)
    if not txt('nbodega'):
        raise ValueError('Fila %s: nBodega es obligatorio.' % index)
    days = _decimal(normalized.get('dias'), 'Dias', index)
    frequency = _decimal(normalized.get('frecuencia'), 'Frecuencia', index)
    # La API puede omitir Ingresos en algún producto. El valor queda marcado
    # como no informado, en lugar de confundirlo con un cero enviado por la API.
    income_raw = normalized.get('ingresos')
    income_reported = income_raw is not None and str(income_raw).strip() != ''
    income = _decimal(income_raw, 'Ingresos', index) if income_reported else Decimal('0')
    # El ERP entrega Ventas en USD. Un importe de cero se distingue de un dato ausente.
    sales_raw = normalized.get('ventas')
    sales_reported = sales_raw is not None and str(sales_raw).strip() != ''
    sales = _decimal(sales_raw, 'Ventas', index) if sales_reported else Decimal('0')
    if days != days.to_integral_value() or frequency != frequency.to_integral_value() or days < 0 or frequency < 0:
        raise ValueError('Fila %s: Dias y Frecuencia deben ser enteros no negativos.' % index)
    return {
        'warehouse_code': warehouse,
        'warehouse_name': txt('nbodega'),
        'warehouse_name_key': ' '.join(txt('nbodega').upper().split()),
        'product_code': code,
        'product_name': txt('nproducto') or code,
        'line_name': txt('nlinea') or 'SIN LÍNEA',
        'brand': txt('marca') or 'SIN MARCA',
        'supplier': txt('proveedor') or 'SIN PROVEEDOR',
        'movement_date': _date(normalized.get('fecha'), index),
        'days': int(days),
        'stock_qty': float(_decimal(normalized.get('stock'), 'Stock', index)),
        'income_qty': float(income),
        'income_reported': income_reported,
        'sales_qty': float(sales),
        'sales_reported': sales_reported,
        'frequency': int(frequency),
    }


def prepare_stock_rows(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('getstockmov no devolvió registros; se conservó la información anterior.')
    seen = {}
    for index, row in enumerate(rows, 1):
        values = normalize_stock(row, index)
        key = (values['warehouse_code'], values['product_code'])
        if key in seen and seen[key] != values:
            raise ValueError('Fila %s: producto %s repetido con datos diferentes en Bodega %s.' % (
                index, key[1], key[0]))
        seen[key] = values
    return seen
