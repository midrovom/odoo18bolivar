# -*- coding: utf-8 -*-
{
    'name': 'Gestión de planes - Solicitudes propias y confirmación de pago',
    'version': '18.0.1.9.0',
    'summary': 'Solicitudes propias, pagos confirmados y límite configurable de préstamos por usuario y cliente',
    'description': (
        'En Solicitudes de plan, el grupo User ve solo las solicitudes que creó '
        'y no ve las que están en Generado (disbursed). Los otros perfiles '
        'conservan su vista original. Antes de ejecutar el pago nativo, se abre '
        'una confirmación con Continuar/Cancelar. No modifica módulos existentes.'
    ),
    'author': 'Callphone',
    'category': 'Accounting',
    'license': 'AGPL-3',
    'depends': [
        'loan_management_payment_center',
        'loan_management_visibility',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/loan_request_menu.xml',
        'data/loan_limit_parameter.xml',
        'views/loan_limit_settings.xml',
        'wizard/payment_confirmation_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
