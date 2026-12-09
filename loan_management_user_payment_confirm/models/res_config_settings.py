# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    max_active_loans_per_partner_user = fields.Integer(
        string='Máximo de préstamos simultáneos por cliente y usuario',
        config_parameter='loan_management_user_payment_confirm.max_active_loans_per_partner_user',
        default=3,
        help='Cantidad máxima de solicitudes activas que un mismo usuario '
             'puede tener para un mismo cliente. No cuentan los estados '
             'Pendiente, Rechazado y Cerrado.',
    )

    @api.constrains('max_active_loans_per_partner_user')
    def _check_max_active_loans_per_partner_user(self):
        for record in self:
            if record.max_active_loans_per_partner_user < 1:
                raise ValidationError(_('El máximo de préstamos debe ser al menos 1.'))
