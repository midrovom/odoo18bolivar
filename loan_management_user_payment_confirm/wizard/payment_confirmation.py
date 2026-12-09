# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class LoanPaymentConfirmation(models.TransientModel):
    _name = 'loan.payment.confirmation'
    _description = 'Confirmación del pago de una cuota'

    repayment_line_id = fields.Many2one(
        'repayment.line', string='Plan / cuota', required=True, readonly=True,
        ondelete='cascade',
    )
    partner_id = fields.Many2one(
        'res.partner', string='Cliente', related='repayment_line_id.partner_id',
        readonly=True,
    )
    total_amount = fields.Float(
        string='Total_Plan', related='repayment_line_id.total_amount',
        readonly=True, digits=(16, 2),
    )
    source = fields.Selection(
        [('native', 'Plan'), ('center', 'Pago')],
        string='Origen', required=True, readonly=True, default='native',
    )
    def action_continue(self):
        self.ensure_one()
        if self.create_uid != self.env.user and not self.env.su:
            raise AccessError(_('Solo puede confirmar sus propias operaciones.'))
        line = self.repayment_line_id
        if not line.exists():
            raise UserError(_('La cuota seleccionada ya no existe.'))
        line.check_access('write')
        if line.state == 'paid' or line.invoice:
            raise UserError(_('La cuota ya no está disponible para registrar su pago.'))
        if self.source == 'center':
            # Revalidate the payment-center requirements at confirmation time.
            line._check_payment_center_line()

        # This invokes the existing payment-center audit and native business
        # method, including pending-amount checks and the native popup.
        return line._execute_payment_after_confirmation()
