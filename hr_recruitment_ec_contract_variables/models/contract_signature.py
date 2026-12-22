"""Impresión de las firmas que la plantilla separa mediante espacios."""
import re
from collections import deque

from lxml import etree, html
from markupsafe import Markup, escape


_ROLES = re.compile(
    r"((?:EL/LA |EL |LA )?EMPLEADOR(?:/A|A)?)\s+"
    r"((?:EL/LA |EL |LA )?TRABAJADOR(?:/A|A)?)", re.I
)
_BREAKS = {"br", "p", "div", "section", "li", "h1", "h2", "h3", "td", "tr"}
_PROTECTED = {"table", "img", "svg", "hr", "object", "iframe", "script", "style", "input"}


def _last_lines(root):
    """Conservar el origen de cada línea aunque contenga etiquetas de formato."""
    lines = deque(maxlen=4)
    parts = []
    for event, node in etree.iterwalk(root, events=("start", "end")):
        if node.tag in _BREAKS or node.tag in _PROTECTED:
            if parts:
                text = "".join(parts).replace("\u200b", "").replace("\ufeff", "")
                if text.strip():
                    lines.append((origin, text))
                parts.clear()
            if node.tag in _PROTECTED:
                # No tocar firmas ya maquetadas, imágenes ni anexos posteriores.
                lines.clear()
        field = "text" if event == "start" else "tail"
        value = getattr(node, field)
        if value and (field == "tail" or isinstance(node.tag, str)):
            if not parts:
                origin = (node, field)
            parts.append(value)
    return list(lines)


def _columns(line):
    # Los nombres pueden contener espacios dobles. La separación entre las
    # dos firmas es el tramo de espacios más largo de la línea.
    gap = max(re.finditer(r"\s{3,}|\t+", line.rstrip()), key=lambda m: len(m[0]), default=None)
    if not gap:
        return None
    # Los espacios no separables que pegó el editor no deben impedir que
    # un nombre extenso ocupe dos líneas en su propia columna.
    return tuple(part.strip().replace("\xa0", " ") for part in (line[:gap.start()], line[gap.end():]))


def _remove_end(root, origin):
    """Retirar solo las líneas reconocidas al final de la copia para imprimir."""
    node, field = origin
    if field == "text":
        node.text = None
        del node[:]
    while node is not root:
        node.tail = None
        parent = node.getparent()
        del parent[parent.index(node) + 1:]
        if node.tag not in _PROTECTED | {"br"} and not len(node) and not (node.text or "").strip():
            parent.remove(node)
        node = parent


def _signature_table(roles, names, numbers, rules):
    table = html.Element("table", attrib={
        "class": "table-borderless o_ec_contract_signatures",
        "width": "100%",
        "style": "width:100%; table-layout:fixed; border-collapse:collapse; "
                 "border:0 !important; margin:0; page-break-inside:avoid; break-inside:avoid;",
    })
    row = etree.SubElement(etree.SubElement(table, "tbody"), "tr",
                           style="page-break-inside:avoid; border:0 !important;")
    for index, align in enumerate(("left", "center")):
        if index:
            etree.SubElement(row, "td", width="6%", style="width:6%; border:0 !important; padding:0;")
        cell = etree.SubElement(row, "td", width="47%", style=(
            "width:47%; border:0 !important; vertical-align:top; padding:0; "
            f"white-space:normal; word-wrap:break-word; text-align:{align} !important;"
        ))
        if rules:
            etree.SubElement(cell, "div", style=(
                f"margin:0; white-space:nowrap; overflow:hidden; text-align:{align} !important;"
            )).text = rules[index]
        for value, extra in ((roles[index], "font-weight:bold;"),
                             (names[index], "white-space:normal;"),
                             (numbers[index], "white-space:nowrap;")):
            etree.SubElement(cell, "div", style=(
                f"margin:0; padding:0; text-align:{align} !important; {extra}"
            )).text = value
    return table


def format_contract_signature(content):
    """Usar los datos ya guardados en el contrato, incluso en reimpresiones."""
    if not content or "trabajador" not in content.lower() or "empleador" not in content.lower():
        return content
    root = html.fragment_fromstring(str(content), create_parent="div")
    lines = _last_lines(root)
    if len(lines) < 3:
        return content
    roles = _ROLES.fullmatch(" ".join(lines[-3][1].split()))
    if not roles:
        return content
    names = _columns(lines[-2][1])
    numbers = _columns(lines[-1][1])
    if not names or not numbers or not names[1] or not re.search(r"\d", numbers[1]):
        return content
    # Conservar las rayas originales y centrarlas con su respectiva firma.
    rules = None
    if len(lines) == 4:
        match = re.fullmatch(r"(_{4,})\s+(_{4,})", lines[0][1].strip())
        if match:
            rules = match.groups()
    _remove_end(root, lines[-4 if rules else -3][0])
    root.append(_signature_table(roles.groups(), names, numbers, rules))
    result = str(escape(root.text or "")) + "".join(
        html.tostring(child, encoding="unicode", method="html") for child in root
    )
    return Markup(result) if isinstance(content, Markup) else result
