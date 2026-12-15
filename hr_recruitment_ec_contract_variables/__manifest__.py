{
    'name': 'Recruitment EC - Variables dinámicas adicionales',
    'summary': 'Variables de cargo, salario en texto, terminación, prueba y duración de contratos',
    'version': '18.0.1.3.0',
    'category': 'Human Resources/Recruitment',
    'author': 'Custom Development',
    'license': 'LGPL-3',
    'depends': ['hr_recruitment_ec_contract'],
    'data': [
        'data/document_variable.xml',
        'views/document_template_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'hr_recruitment_ec_contract_variables/static/src/css/document_variable_style.css',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
