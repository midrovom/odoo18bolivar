"""Alineación en la copia generada, sin escribir sobre el HTML de la plantilla."""
import re

from lxml import html
from markupsafe import Markup


ALIGNMENTS = ("left", "center", "right", "justify")
_TEXT_BLOCKS = ("div", "p", "li", "blockquote", "section", "article", "address", "dd", "dt")
# Dejar intactas las demás declaraciones, incluidas las imágenes de fondo.
_ALIGN_DECLARATION = re.compile(r"(?:^|;)\s*text-align\s*:[^;]*", re.IGNORECASE)


def align_document(content, alignment):
    """Dar a los párrafos la misma alineación en el texto generado y en el PDF."""
    if not content or alignment not in ALIGNMENTS:
        return content

    # El contenedor también permite alinear texto suelto o separado por <br>.
    root = html.fragment_fromstring(str(content), create_parent="div")
    rule = f"text-align: {alignment} !important;"
    for block in root.iter(*_TEXT_BLOCKS):
        if next(block.iterancestors("table"), None) is not None:
            continue
        style = _ALIGN_DECLARATION.sub("", block.get("style", "")).strip(" ;")
        block.set("style", f"{style}; {rule}" if style else rule)

    result = html.tostring(root, encoding="unicode", method="html")
    return Markup(result) if isinstance(content, Markup) else result
