from odoo import fields, models

from .document_alignment import align_document
from .contract_employer import BRANCH_KEY, employer_keys, insert_employer


class HrEcDocumentTemplate(models.Model):
    _inherit = "hr.ec.document.template"

    ec_text_alignment = fields.Selection(
        selection=[
            ("original", "Conservar formato"),
            ("left", "Izquierda"),
            ("center", "Centrado"),
            ("right", "Derecha"),
            ("justify", "Justificado"),
        ],
        string="Alineación del texto",
        default="original",
        required=True,
        help="Se aplica a los párrafos de esta plantilla al generar el documento. "
             "Elige Conservar formato para volver a las alineaciones del editor.",
    )

    def render_document(self, record):
        content = super().render_document(record)
        return align_document(content, self.ec_text_alignment)

    def _replace_dynamic_variables(self, html, record):
        if html:
            keys = employer_keys(html)
            if record._name != "hr.contract":
                keys.intersection_update({BRANCH_KEY})
            if keys:
                variables = self.env["hr.ec.document.variable"].search([
                    ("active", "=", True),
                    ("key", "in", list(keys)),
                ])
                if variables:
                    employee = record if record._name == "hr.employee" else record.employee_id
                    html = insert_employer(html, employee, {v.key for v in variables})
        return super()._replace_dynamic_variables(html, record)
