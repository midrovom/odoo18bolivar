from odoo import api, fields, models

from .contract_signature import format_contract_signature
from .contract_text import (
    days_to_text, duration_to_days, end_date_to_text,
    salary_to_text, salary_integer_text, salary_cents_text,
)


class HrContract(models.Model):
    _inherit = 'hr.contract'

    def _ec_contract_print_html(self):
        self.ensure_one()
        return format_contract_signature(self.ec_rendered_text)

    date_end_text = fields.Char(
        string='Terminación de contrato (texto)',
        compute='_compute_ec_date_end_text',
        store=False,
    )
    wage_text = fields.Char(
        string='Salario en texto',
        compute='_compute_ec_wage_text',
        store=False,
    )
    ec_wage_integer_text = fields.Char(
        string='Salario entero (texto)',
        compute='_compute_ec_wage_text',
        store=False,
    )
    ec_wage_cents_text = fields.Char(
        string='Centavos (texto)',
        compute='_compute_ec_wage_text',
        store=False,
    )
    ec_trial_days_text = fields.Char(
        string='Días de prueba (texto)',
        compute='_compute_ec_template_days_text',
        store=False,
    )
    ec_duration_days_text = fields.Char(
        string='Duración en días (texto)',
        compute='_compute_ec_template_days_text',
        store=False,
    )

    @api.depends('date_end')
    def _compute_ec_date_end_text(self):
        for rec in self:
            rec.date_end_text = end_date_to_text(rec.date_end)

    @api.depends('wage')
    def _compute_ec_wage_text(self):
        for rec in self:
            rec.wage_text = salary_to_text(rec.wage)
            rec.ec_wage_integer_text = salary_integer_text(rec.wage)
            rec.ec_wage_cents_text = salary_cents_text(rec.wage)

    @api.depends('ec_document_template_id', 'ec_document_template_id.trial_days',
                 'ec_document_template_id.duration_months')
    def _compute_ec_template_days_text(self):
        for rec in self:
            template = rec.ec_document_template_id
            rec.ec_trial_days_text = days_to_text(template.trial_days) if template else ''
            rec.ec_duration_days_text = days_to_text(duration_to_days(template.duration_months)) if template else ''
