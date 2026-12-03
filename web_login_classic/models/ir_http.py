from odoo import api, models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        info = super().session_info()
        # El cliente nativo elimina web.lastConnectedUser cuando recibe False.
        info['quick_login'] = False
        return info

    @api.model
    def get_frontend_session_info(self):
        info = super().get_frontend_session_info()
        info['quick_login'] = False
        return info
