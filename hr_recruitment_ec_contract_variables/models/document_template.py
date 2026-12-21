from odoo import models

from .contract_employer import employer_keys, insert_employer


class HrEcDocumentTemplate(models.Model):
    _inherit = "hr.ec.document.template"

    def _replace_dynamic_variables(self, html, record):
        if html and record._name == "hr.contract":
            keys = employer_keys(html)
            if keys:
                variables = self.env["hr.ec.document.variable"].search([
                    ("active", "=", True),
                    ("key", "in", list(keys)),
                ])
                if variables:
                    html = insert_employer(html, record.employee_id, {v.key for v in variables})
        return super()._replace_dynamic_variables(html, record)
