{
    'name': 'Recruitment EC - Variables dinámicas adicionales',
    'summary': 'Variables de contratación, datos del empleador y margen del PDF de Contrato EC',
    'version': '18.0.1.15.0',
    'category': 'Human Resources/Recruitment',
    'author': 'Custom Development',
    'license': 'LGPL-3',
    'depends': ['hr_recruitment_ec_contract'],
    'data': [
        'data/document_variable.xml',
        'views/document_template_views.xml',
        'report/contract_paperformat.xml',
        'report/contract_signature.xml',
    ],
    'assets': {
        'web.report_assets_common': [
            'hr_recruitment_ec_contract_variables/static/src/css/contract_print.css',
        ],
        'web.assets_backend': [
            'hr_recruitment_ec_contract_variables/static/src/css/document_variable_style.css',
            'hr_recruitment_ec_contract_variables/static/src/css/document_alignment.css',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
