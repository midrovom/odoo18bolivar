from odoo import api, models
from odoo.addons.sale_report.models.sale_report import to_decimal, format_millions


class SalesReportTipo(models.Model):
    _inherit = 'sales.report.tipo'

    @api.model
    def ensure_product_type_option(self):
        options = self.with_context(active_test=False)
        if not options.search([('code', '=', '5')], limit=1):
            options.create({
                'code': '5',
                'name': 'Tipo de productos',
                'active': True,
            })
        return True


class JsonSalesReport(models.TransientModel):
    _inherit = 'json.sales.report'

    def _get_api_data(self, date_from, date_to, tipo_code):
        rows = super()._get_api_data(date_from, date_to, tipo_code)
        if str(tipo_code) != '5' or not self.env.context.get('sale_report_product_type_payload'):
            return rows

        # Conservar también los importes originales para sumar antes de redondear,
        # igual que el módulo base. Se mantienen sus filtros y cálculos.
        return [dict(row, vendedor=(row.get('vendedor'), row.get('localidad'),
                                     tuple(float(row.get(field) or 0) for field in
                                           ('costo', 'ventas', 'utilidad', 'ptarjeta'))))
                for row in rows]

    @api.model
    def processed_data(self, date_from, date_to, tipo):
        if str(tipo) != '5':
            return super().processed_data(date_from, date_to, tipo)

        report = self.with_context(sale_report_product_type_payload=True)
        result = super(JsonSalesReport, report).processed_data(date_from, date_to, '5')
        for empresa in result.get('empresas', []):
            empresa['mostrar_tipo_producto'] = True
            grupos = {}
            for vendedor in empresa.get('vendedores', []):
                nombre, raw_localidad, importes = vendedor['vendedor']
                localidad = str(raw_localidad or '').strip().upper()
                etiqueta = {
                    'PRT': 'PRT - Productos',
                    'SER': 'SER - Servicios',
                }.get(localidad, localidad or 'Sin tipo')
                vendedor['vendedor'] = nombre
                vendedor['localidad'] = localidad
                vendedor['tipo_producto'] = etiqueta
                grupo = grupos.setdefault(localidad, {
                    'etiqueta': etiqueta, 'vendedores': [], 'importes': [0.0] * 4,
                })
                grupo['vendedores'].append(vendedor)
                for i, importe in enumerate(importes):
                    grupo['importes'][i] += importe

            vendedores_ordenados = []
            for localidad in sorted(grupos, key=lambda code: (
                    {'PRT': 0, 'SER': 1}.get(code, 2 if code else 3), code)):
                grupo = grupos[localidad]
                vendedores = grupo['vendedores']
                costo, ventas, utilidad, ptarjeta = map(to_decimal, grupo['importes'])
                vendedores[0]['localidad_rowspan'] = len(vendedores)
                vendedores[-1]['subtotal_localidad'] = {
                    'etiqueta': grupo['etiqueta'],
                    'costo_fmt': format_millions(costo),
                    'ventas_fmt': format_millions(ventas),
                    'rentabilidad_fmt': format_millions(utilidad),
                    'utilidad': to_decimal(utilidad / ventas * 100 if ventas else 0),
                    'ptarjeta_fmt': format_millions(ptarjeta),
                }
                vendedores_ordenados.extend(vendedores)

            empresa['vendedores'] = vendedores_ordenados
            # La columna Total original abarca el detalle y los nuevos subtotales.
            empresa['filas_detalle_localidad'] = len(vendedores_ordenados) + len(grupos)
        return result
