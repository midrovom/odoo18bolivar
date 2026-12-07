from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    website_multi_stock_warehouse_ids = fields.Many2many(
        comodel_name='stock.warehouse',
        related='website_id.multi_stock_warehouse_ids',
        readonly=False,
        string='Almacenes para stock web',
        domain="[('company_id', '=', website_company_id), ('active', '=', True)]",
    )
