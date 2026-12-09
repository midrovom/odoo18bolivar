# -*- coding: utf-8 -*-
"""Present loan requests in read-only mode to the Contabilidad profile.

The native loan_management_visibility module intentionally gives this role
read access only to generated loans.  Never relax the model ACL: editing a
loan must still require User/Manager permissions.

Odoo 18 can render loan.request forms in edit mode unless the view disables it.
A read-only operator could otherwise try to save a field / run a workflow
button and get a misleading ACL error ("No puede modificar Loan Request").
"""
from lxml import etree
from odoo import models

ACCOUNTING_GROUP = 'loan_management_visibility.loan_management_group_disbursed_viewer'
MANAGER_GROUP = 'advanced_loan_management.loan_management_group_manager'
USER_GROUP = 'advanced_loan_management.loan_management_group_user'


class LoanRequest(models.Model):
    _inherit = 'loan.request'

    def _is_accounting_readonly(self):
        """Do not change any view for User, Manager, or elevated operators."""
        user = self.env.user
        return (
            not self.env.su
            and user.has_group(ACCOUNTING_GROUP)
            and not user.has_group(MANAGER_GROUP)
            and not user.has_group(USER_GROUP)
        )

    def get_view(self, view_id=None, view_type='form', **options):
        view = super().get_view(view_id=view_id, view_type=view_type, **options)
        if view_type not in ('form', 'list') or not self._is_accounting_readonly():
            return view
        if not view.get('arch'):
            return view

        arch = etree.fromstring(view['arch'].encode('utf-8') if isinstance(view['arch'], str)
                                else view['arch'])
        # These are normal, client-side view flags: do not grant write/create
        # ACLs merely to avoid the popup.  Keep record rules unchanged.
        for attribute in ('edit', 'create', 'delete'):
            arch.set(attribute, 'false')

        if view_type == 'form':
            # Exclude every custom business-object button that could change a
            # loan or a repayment line (close, disburse, approve, pay, etc.).
            # The native 'Imprimir plan' is bound as an ir.actions.report under
            # the Print menu, so printing is preserved.
            for button in list(arch.xpath('.//button[@type="object"]')):
                button.getparent().remove(button)
        else:
            arch.set('import', 'false')
            for button in list(arch.xpath('.//button[@type="object"]')):
                button.getparent().remove(button)

        view = dict(view)  # Never mutate a shared/cached parent view dictionary.
        view['arch'] = etree.tostring(arch, encoding='unicode')
        return view
