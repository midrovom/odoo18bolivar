from unittest import TestCase

from lxml import html
from markupsafe import Markup

from ..models.contract_signature import format_contract_signature
from ..models.document_alignment import align_document


class TestContractSignature(TestCase):
    def setUp(self):
        self.rows = [
            "_" * 39 + "&nbsp;" * 92 + "_" * 39,
            "<strong>EL/LA EMPLEADOR/A</strong>" + "&nbsp;" * 115 +
            "<strong>EL/LA TRABAJADOR/A</strong>",
            "Empresa &amp; Asociados." + " " * 116 + "PÉREZ  LÓPEZ ANA MARÍA",
            "0012345678001" + "&nbsp;" * 125 + "0012345678",
        ]

    def test_employee_column_and_original_data(self):
        src = Markup("<div><p>Texto anterior.</p><p>" + "<br/>".join(self.rows) + "</p></div>")
        for mode in ("original", "justify", "left", "center", "right"):
            with self.subTest(mode=mode):
                out = format_contract_signature(align_document(src, mode))
                self.assertIsInstance(out, Markup)
                root = html.fragment_fromstring(str(out), create_parent="div")
                table, = root.xpath(".//table")
                self.assertIn("page-break-inside:avoid", table.get("style"))
                employer, spacer, worker = table.xpath("./tbody/tr/td")
                self.assertEqual(spacer.text_content(), "")
                self.assertEqual(employer.xpath("./div/text()"), [
                    "_" * 39, "EL/LA EMPLEADOR/A", "Empresa & Asociados.", "0012345678001",
                ])
                self.assertEqual(worker.xpath("./div/text()"), [
                    "_" * 39, "EL/LA TRABAJADOR/A", "PÉREZ  LÓPEZ ANA MARÍA", "0012345678",
                ])
                for node in worker.xpath("./div[text()]"):
                    self.assertIn("text-align:center !important", node.get("style"))
                self.assertEqual(root.text_content().count("Texto anterior."), 1)
                self.assertEqual(root.text_content().count("TRABAJADOR/A"), 1)
                self.assertEqual(format_contract_signature(out), out)

    def test_nested_blocks_and_long_name(self):
        name = "DE LA TORRE " * 5 + "ANA MARÍA"
        self.rows[2] = "<span>Empresa</span>" + "&nbsp;" * 75 + "<b>" + name + "</b>"
        content = '<p data-key="keep">Texto &amp; firma</p>' + "".join(
            "<p><span>" + row + "</span></p>" for row in self.rows
        ) + "<p><br/></p>"
        out = format_contract_signature(content)
        root = html.fragment_fromstring(out, create_parent="div")
        self.assertEqual(root.xpath('.//p[@data-key="keep"]/text()'), ["Texto & firma"])
        worker, = root.xpath(".//tr/td[last()]")
        self.assertEqual(worker[-2].text, name)
        self.assertIn("white-space:normal", worker[-2].get("style"))
        self.assertEqual(worker[-1].text, "0012345678")
        self.assertIn("white-space:nowrap", worker[-1].get("style"))

    def test_body_and_empty_company_id(self):
        self.rows[3] = "&nbsp;" * 100 + "0012345678"
        src = '<p>EL/LA TRABAJADOR/A con cédula 0012345678.<br><br>' + "<br>".join(self.rows) + "</p>"
        out = format_contract_signature(src)
        self.assertEqual(out.count("0012345678"), 2)
        self.assertIn("EL/LA TRABAJADOR/A con cédula 0012345678.", out)
        self.assertEqual(html.fromstring(out).xpath(".//td[last()]/div[last()]/text()"), ["0012345678"])

    def test_do_not_replace_other_content(self):
        body = "<br>".join(self.rows)
        for src in (False, "", "<p>El empleador y el trabajador convienen...</p>",
                    "<table><tr><td>" + body + "</td></tr></table>",
                    body + '<img src="firma.png">', body + "<p>Anexo firmado</p>",
                    "<br>".join(self.rows[:-1])):
            self.assertIs(format_contract_signature(src), src)
