# -*- coding: utf-8 -*-
"""Configurable limit of concurrent loan requests per client AND creator.

The unmodified native advanced_loan_management.loan_request.create() rejects a
new request as soon as *any* ongoing loan is found for the client.  This addon
replaces only that particular lookup, retaining the native creation process,
sequence generation, and every other installed create() extension.
"""
from odoo import _, api, models
from odoo.exceptions import UserError

PARAMETER = 'loan_management_user_payment_confirm.max_active_loans_per_partner_user'
NATIVE_GUARD_CONTEXT = '_loan_user_limit_native_guard_already_checked'
# Match the native rule: draft/rejected/closed do not consume active places.
NON_ACTIVE_STATES = ('draft', 'rejected', 'closed')
NATIVE_EXCLUDED_STATES = ('draft', 'rejected', 'closed')


class LoanRequest(models.Model):
    _inherit = 'loan.request'

    @api.model
    def _loan_user_limit(self):
        raw = self.env['ir.config_parameter'].sudo().get_param(PARAMETER, default='3')
        try:
            value = int(raw)
        except (ValueError, TypeError):
            value = 3
        return max(1, value)

    @api.model
    def _loan_user_limit_lock_partner(self, partner_id):
        """Serialize simultaneous creations/activations for the same client."""
        if partner_id:
            self.env.cr.execute('SELECT id FROM res_partner WHERE id = %s FOR UPDATE', (partner_id,))

    @api.model
    def _loan_user_limit_check(self, partner_id, creator_id, exclude_id=None):
        if not partner_id or not creator_id:
            return
        domain = [
            ('partner_id', '=', partner_id),
            ('create_uid', '=', creator_id),
            ('state', 'not in', list(NON_ACTIVE_STATES)),
        ]
        if exclude_id:
            domain.append(('id', '!=', exclude_id))
        # sudo is intentionally confined to counting: record rules must not
        # cause the same creator's other-company loans to be missed.
        count = self.sudo().search_count(domain)
        maximum = self._loan_user_limit()
        if count >= maximum:
            raise UserError(_(
                'El cliente ya tiene %(count)s préstamos activos registrados '
                'por este usuario.'
            ) % {'count': count})

    @api.model
    def _loan_user_limit_is_native_search(self, domain):
        """Recognize only the *exact* search in the native create method."""
        if not isinstance(domain, (list, tuple)) or len(domain) != 2:
            return False
        first, second = domain
        try:
            return (
                len(first) == 3 and first[0] == 'partner_id' and first[1] == '='
                and len(second) == 3 and second[0] == 'state'
                and second[1] == 'not in'
                and tuple(second[2]) == NATIVE_EXCLUDED_STATES
            )
        except (TypeError, ValueError):
            return False

    @api.model
    def search(self, domain, offset=0, limit=None, order=None, count=False):
        # Odoo 18 separates search and search_count. Accept the old optional
        # count flag only for callers inherited from the original addon.
        if count:
            return self.search_count(domain, limit=limit)
        if (self.env.context.get(NATIVE_GUARD_CONTEXT)
                and self._loan_user_limit_is_native_search(domain)):
            return self.browse()
        return super().search(domain, offset=offset, limit=limit, order=order)

    @api.model
    def search_count(self, domain, limit=None):
        # Preserve the exact native one-loan lookup bypass if the migrated
        # dependency uses search_count instead of search to check existence.
        if (self.env.context.get(NATIVE_GUARD_CONTEXT)
                and self._loan_user_limit_is_native_search(domain)):
            return 0
        return super().search_count(domain, limit=limit)

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        # Keep the original per-request check even for Odoo 18 batch creates.
        # Creating one at a time makes earlier records count toward the cap.
        for vals in vals_list:
            values = dict(vals)
            partner_id = values.get('partner_id')
            if partner_id:
                self._loan_user_limit_lock_partner(partner_id)
                self._loan_user_limit_check(partner_id, self.env.uid)
            guarded = self.with_context(**{NATIVE_GUARD_CONTEXT: True})
            record = super(LoanRequest, guarded).create([values])
            # The guard must not remain on the recordset returned to callers.
            records += record.with_env(self.env)
        return records

    def write(self, vals):
        # Only check workflows that would ADD an active loan, or move an
        # already-active loan to a different client. Other writes unchanged.
        if not ({'state', 'partner_id'} & set(vals)):
            return super().write(vals)
        for loan in self:
            target_partner = vals.get('partner_id', loan.partner_id.id)
            target_state = vals.get('state', loan.state)
            became_active = loan.state in NON_ACTIVE_STATES and target_state not in NON_ACTIVE_STATES
            changed_client_while_active = (
                'partner_id' in vals and target_partner != loan.partner_id.id
                and target_state not in NON_ACTIVE_STATES
            )
            if became_active or changed_client_while_active:
                loan._loan_user_limit_lock_partner(target_partner)
                loan._loan_user_limit_check(target_partner, loan.create_uid.id, exclude_id=loan.id)
            # Individual writes keep the counter accurate for batched state
            # changes, unlike a single batch write that could exceed the cap.
            super(LoanRequest, loan).write(vals)
        return True
