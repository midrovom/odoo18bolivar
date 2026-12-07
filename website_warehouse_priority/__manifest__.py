{
    "name": "Prioridades de Bodegas",
    "version": "18.0.2.0.0",
    "category": "Sales",
    "summary": "Filtra stock web por bodegas asignadas y reparte pedidos por prioridad",
    "author": "CivilArt",
    "license": "LGPL-3",
    "depends": ["website_sale_stock", "stock_inventory_web_sync"],
    "data": [
        "security/ir.model.access.csv",
        "security/warehouse_rules.xml",
        "views/website_warehouse_priority_views.xml",
        "views/menu_views.xml",
        "views/sale_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
