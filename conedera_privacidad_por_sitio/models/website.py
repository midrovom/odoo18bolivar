# -*- coding: utf-8 -*-
from odoo import fields, models


class Website(models.Model):
    _inherit = "website"

    conedera_credit_privacy = fields.Boolean(
        string="Mostrar autorización crediticia como política de privacidad",
        default=False,
        help=(
            "Solo en este sitio web, la página /terminos-y-condiciones mostrará "
            "la autorización crediticia y el artículo 55.1 del COGEP. "
            "En los demás sitios seguirá el aviso original."
        ),
    )
