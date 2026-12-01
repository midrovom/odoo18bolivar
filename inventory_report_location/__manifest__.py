# -*- coding: utf-8 -*-
{
    'name': 'Inventory Report Location',
    'summary': 'Informe PDF de inventario por fecha, ubicaciones y categorías',
    'description': '''
    Extiende el informe de existencias de Odoo 18 con filtros por ubicaciones,
    categorías y fecha, incluyendo una impresión PDF con cantidades, costos
    y valor de stock según los permisos del usuario.
    ''',
    'category': 'Inventory/Reporting',
    'version': '18.0.1.0.0',
    'author': 'Mauricio Idrovo',
    'company': 'Callphone sa',
    'website': 'https://www.callphoneecuador.com',
    'depends': ['stock'],
    'data': [
        'security/groups/security_group_data.xml',
        'wizards/stock_quantity_history_wizard.xml',
        'reports/stock_quantity_history_report.xml',
        'reports/stock_quantity_history_template.xml',
        'views/stock_quantity_view.xml',
    ],
    # El parche OWL de Odoo 16 importaba un controlador inexistente en 18;
    # se usan las vistas nativas de Odoo 18 sin cargar assets incompatibles.
    'assets': {},
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
    'auto_install': False,
}
