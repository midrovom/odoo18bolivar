{
    'name': 'Reporte de Ventas - Tipo de productos',
    'version': '18.0.1.1.0',
    'summary': 'Desglose de vendedores por productos y servicios (opción 5)',
    'category': 'Reporting',
    'depends': ['sale_report'],
    'data': ['data/sales_report_tipo.xml'],
    'assets': {
        'web.assets_backend': [
            'sale_report_product_type/static/src/xml/sale_report.xml',
        ],
    },
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
    'auto_install': False,
}
