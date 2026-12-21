from unittest import TestCase

from lxml import html
from markupsafe import Markup

from ..models.document_alignment import align_document


class TestDocumentAlignment(TestCase):
    def test_original_is_unchanged(self):
        content = Markup('<p style="text-align:right">Texto &amp; más</p>')
        for mode in ("original", False, None, "not-a-mode"):
            self.assertIs(align_document(content, mode), content)
        for content in (False, None, ""):
            self.assertIs(align_document(content, "justify"), content)

    def test_alignment_of_all_blocks(self):
        content = (
            'Inicio<br/>Segunda línea<div style="color: black">'
            '<p class="text-start" style="font-size: 11pt; TEXT-ALIGN: left !important; '
            'margin: 2px"><strong>Cláusula</strong> de trabajo</p>'
            '<ol><li>Primer punto</li></ol><blockquote>Cita</blockquote></div>'
        )
        for mode in ("left", "center", "right", "justify"):
            with self.subTest(mode=mode):
                result = align_document(content, mode)
                tree = html.fromstring(result)
                self.assertEqual(tree.text, "Inicio")
                for node in tree.iter("div", "p", "li", "blockquote"):
                    style = node.get("style", "")
                    self.assertEqual(style.lower().count("text-align:"), 1)
                    self.assertIn(f"text-align: {mode} !important;", style)
                paragraph = tree.find(".//p")
                self.assertIn("font-size: 11pt", paragraph.get("style"))
                self.assertIn("margin: 2px", paragraph.get("style"))
                self.assertEqual(paragraph.find("strong").text, "Cláusula")
                self.assertEqual(paragraph.get("class"), "text-start")

    def test_untouched_titles_and_tables(self):
        content = Markup(
            '<h1 style="text-align:center">Contrato</h1>'
            '<p>{{EMPRESA_NOMBRE}} &amp; {{EMPRESA_RUC}}</p>'
            '<table><tr><td style="text-align:center"><p>Firma</p></td></tr></table>'
        )
        result = align_document(content, "justify")
        self.assertIsInstance(result, Markup)
        tree = html.fromstring(str(result))
        self.assertEqual(tree.find("h1").get("style"), "text-align:center")
        self.assertEqual(tree.find("p").text, "{{EMPRESA_NOMBRE}} & {{EMPRESA_RUC}}")
        self.assertEqual(tree.find(".//td").get("style"), "text-align:center")
        self.assertIsNone(tree.find(".//td/p").get("style"))
        self.assertNotIn("justify", content)
