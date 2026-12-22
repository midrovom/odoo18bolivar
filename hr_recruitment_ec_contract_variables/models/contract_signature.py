"""Preparar el cuerpo y las firmas del informe de contrato."""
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


def _manual_signatures(root):
    """Separar las firmas hechas con espacios sin consultar datos actuales."""
    lines = _last_lines(root)
    if len(lines) < 3:
        return None
    roles = _ROLES.fullmatch(" ".join(lines[-3][1].split()))
    if not roles:
        return None
    names = _columns(lines[-2][1])
    numbers = _columns(lines[-1][1])
    if not names or not numbers or not names[1] or not re.search(r"\d", numbers[1]):
        return None
    rules = len(lines) == 4 and re.fullmatch(r"(_{4,})\s+(_{4,})", lines[0][1].strip())
    _remove_end(root, lines[-4 if rules else -3][0])
    return list(zip(roles.groups(), names, numbers))


def _table_signatures(root):
    """Aceptar también la tabla final del módulo base y sus variantes de dos columnas."""
    tables = root.xpath(".//table")
    if not tables:
        return None
    table = tables[-1]
    if table.xpath("ancestor::table | .//table | .//img | .//svg | .//input | .//object"):
        return None
    # No desplazar ni eliminar anexos u otros elementos que no sean firmas.
    if table.xpath("following::text()[normalize-space()] | following::img | following::svg"):
        return None
    columns = [[], []]
    for row in table.xpath("./tr | ./thead/tr | ./tbody/tr | ./tfoot/tr"):
        cells = row.xpath("./td | ./th")
        if len(cells) == 3 and not cells[1].text_content().strip():
            cells.pop(1)
        if len(cells) != 2:
            return None
        for col, cell in zip(columns, cells):
            for _, value in _last_lines(cell):
                text = value.strip().replace("\xa0", " ")
                if text and text.strip("_"):
                    col.append(text)
    if not all(1 <= len(c) <= 3 for c in columns):
        return None
    if not _ROLES.fullmatch(" ".join((columns[0][0] + " " + columns[1][0]).split())):
        return None
    table.drop_tree()
    return columns


def _print_number(value):
    """Añadir el rótulo a los números sin etiqueta, sin convertirlos a enteros."""
    value = value.strip()
    if not value or value.casefold() == "false":
        return ""
    if re.fullmatch(r"[0-9][0-9 .-]*", value):
        return "C.C " + value
    # Conserva identificaciones que ya llevan C.C, RUC, pasaporte u otra etiqueta.
    return value


def _signature_block(parties):
    """Rótulo, nombre y documento a la izquierda de cada columna."""
    block = html.Element("div", {"class": "o_ec_signatures"})
    for i, values in enumerate(parties):
        if i:
            etree.SubElement(block, "div", {"class": "o_ec_gap"})
        side = "o_ec_worker" if i else "o_ec_employer"
        signer = etree.SubElement(block, "div", {"class": "o_ec_signer " + side})
        role = "EL/LA TRABAJADOR/A" if i else "EL/LA EMPLEADOR/A"
        etree.SubElement(signer, "div", {"class": "o_ec_role"}).text = role
        for kind, text in zip(("name", "number"), values[1:]):
            text = _print_number(text) if kind == "number" else text.strip().upper()
            if not text or text in ("FALSE", "FALSE."):
                continue
            etree.SubElement(signer, "div", {"class": "o_ec_" + kind}).text = text
    return Markup(html.tostring(block, encoding="unicode", method="html"))


def _blank(text):
    return not (text or "").replace("\u200b", "").replace("\ufeff", "").strip()


def _trim_edge(node, first):
    """Quitar solo saltos y párrafos vacíos del borde, sin recortar el texto."""
    if node.tag not in {"p", "div", "span", "font", "strong", "b", "em", "i", "br"}:
        return False
    if node.get("id") or "page-break" in node.get("style", ""):
        return False
    while len(node):
        child = node[0 if first else -1]
        if not _blank(node.text if first else child.tail) or not _trim_edge(child, first):
            break
        child.drop_tree()
    return not len(node) and _blank(node.text)


def _compact_start(root):
    _trim_edge(root, True)
    # Solo se toca el título inicial. Los títulos de cláusulas quedan en su sitio.
    title = root
    while len(title) and _blank(title.text):
        title = title[0]
        if title.tag not in {"div", "p", "h1", "h2", "h3", "h4", "strong", "b", "span"}:
            return
        text = " ".join(title.text_content().split())
        if not text or len(text) > 180 or title.xpath(".//p | .//div | .//h1 | .//h2 | .//h3"):
            continue
        if title.tag not in {"h1", "h2", "h3", "h4"} and not text.upper().startswith("CONTRATO"):
            return
        title.classes.add("o_ec_print_title")
        # La justificación general puede estar marcada con !important en el HTML guardado.
        style = (title.get("style") or "").rstrip(" ;")
        title.set("style", (style + "; " if style else "") + "text-align:center !important;")
        while _blank(title.tail) and title.getnext() is not None:
            following = title.getnext()
            if not _trim_edge(following, True):
                break
            following.drop_tree()
        break


def contract_print_parts(content):
    """Preparar dos fragmentos QWeb solo para imprimir. El campo original no cambia."""
    if not content:
        return Markup(""), Markup("")
    root = html.fragment_fromstring(str(content), create_parent="div")
    _trim_edge(root, False)
    parties = _manual_signatures(root) or _table_signatures(root)
    _compact_start(root)
    _trim_edge(root, False)
    body = str(escape(root.text or "")) + "".join(
        html.tostring(child, encoding="unicode", method="html") for child in root
    )
    return Markup(body), _signature_block(parties) if parties else Markup("")
