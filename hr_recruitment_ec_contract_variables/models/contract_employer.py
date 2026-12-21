"""Nombre y RUC del empleador para las dos variables de Contrato EC."""
import re

from markupsafe import Markup, escape


# Tolerar la llave sobrante en el marcador del ejemplo {{EMPRESA_NOMBRE}}}con.
_EMPLOYER_TOKEN = re.compile(r"\{\{\s*(EMPRESA_NOMBRE|EMPRESA_RUC)\s*\}\}\}?")


def employer_keys(html):
    return set(_EMPLOYER_TOKEN.findall(html))


def employer_values(employee):
    """Los dos datos deben corresponder a la misma entidad del empleado."""
    affiliate = employee and employee.company_config_id
    if affiliate:
        name, ruc = affiliate.name, affiliate.ruc
    else:
        company = employee and employee.company_id
        name = company and company.name
        ruc = company and (company.vat or (company.partner_id and company.partner_id.vat))
    return {"EMPRESA_NOMBRE": name or "", "EMPRESA_RUC": ruc or ""}


def insert_employer(html, employee, active_keys):
    """Sustituir los marcadores activos sin editar la plantilla almacenada."""
    values = employer_values(employee)

    def replace(match):
        key = match.group(1)
        if key not in active_keys:
            return match.group(0)
        # Evitar que un nombre con llaves se interprete como otro marcador.
        text = str(escape(values[key])).replace("{", "&#123;")
        if key == "EMPRESA_NOMBRE" and html[match.end():match.end() + 3].lower() == "con":
            text += " "
        return text

    result = _EMPLOYER_TOKEN.sub(replace, html)
    return Markup(result) if isinstance(html, Markup) else result
