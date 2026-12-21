from odoo import models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _prepare_html(self, html, *args, **kwargs):
        prepared = super()._prepare_html(html, *args, **kwargs)
        if not prepared or self != self.env.ref(
            "hr_recruitment_ec_contract.action_report_ec_contract",
            raise_if_not_found=False,
        ):
            return prepared

        # Odoo ya separó el pie del cuerpo. Omitirlo en todas las hojas
        # del contrato sin alterar el diseño externo de la compañía.
        bodies, html_ids, header, _footer, paperformat = prepared
        return bodies, html_ids, header, None, paperformat
