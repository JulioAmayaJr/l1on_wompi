{
    'name': "Wompi",
    'version': '19.0.1.0.0',
    'category': 'Accounting/Payment Providers',
    'sequence': 350,
    'summary': "Proveedor de pago Wompi El Salvador (Bancoagrícola)",
    'description': " ",
    'depends': ['payment'],
    'data': [
        'views/payment_wompi_templates.xml',
        'views/payment_provider_views.xml',
        'data/payment_provider_data.xml',
    ],
    'demo': [
        'demo/payment_provider_demo.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
    'author': "Codefactory",
    'license': 'LGPL-3',
}
