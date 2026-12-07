{
    'name': 'Analytics Sales - Gerente de Ventas',
    'version': '18.0.1.0.2',
    'summary': 'Gerencia de ventas con rentabilidad limitada a locales autorizados',
    'category': 'Sales/Reporting',
    'license': 'LGPL-3',
    'depends': ['analytics_sales', 'web'],
    'data': [
        'security/groups.xml',
        'views/access_views.xml',
        'data/establishment_backfill.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'analytics_sales_gerente_ventas/static/src/js/dashboard_manager.js',
            'analytics_sales_gerente_ventas/static/src/xml/dashboard_manager.xml',
        ],
    },
    'installable': True,
    'application': False,
}
