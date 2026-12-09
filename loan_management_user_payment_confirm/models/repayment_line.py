# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import UserError


class RepaymentLine(models.Model):
    _inherit = 'repayment.line'

    def action_pay_emi(self):
        """Ask before any actual payment; do not run the parent on opening."""
        self.ensure_one()
        self.check_access('write')
        if self.state == 'paid' or self.invoice:
            raise UserError(_('Esta cuota ya fue pagada o facturada.'))
        source = (
            'center'
            if self.env.context.get('loan_payment_center_consultation')
            else 'native'
        )
        confirmation = self.env['loan.payment.confirmation'].create({
            'repayment_line_id': self.id,
            'source': source,
        })
        return {
            'name': _('Confirmar pago'),
            'type': 'ir.actions.act_window',
            'res_model': 'loan.payment.confirmation',
            'res_id': confirmation.id,
            'view_mode': 'form',
            'view_id': self.env.ref(
                'loan_management_user_payment_confirm.view_loan_payment_confirmation_form'
            ).id,
            'target': 'new',
        }

    def _execute_payment_after_confirmation(self):
        """Private method: execute the fully inherited, audited payment once."""
        self.ensure_one()
        return super(RepaymentLine, self).action_pay_emi()
