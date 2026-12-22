from unittest import TestCase

from lxml import html
from markupsafe import Markup

from ..models.contract_signature import contract_print_parts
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
                out = align_document(src, mode)
                body, signatures = contract_print_parts(out)
                self.assertIsInstance(body, Markup)
                self.assertIsInstance(signatures, Markup)
                self.assertEqual(html.fromstring(body).text_content(), "Texto anterior.")
                root = html.fromstring(signatures)
                self.assertFalse(root.xpath(".//table | .//td"))
                self.assertFalse(root.xpath('.//div[@class="o_ec_sign_rule"] | .//hr'))
                self.assertEqual([line.text_content() for line in root[0]], [
                    "EL/LA EMPLEADOR/A", "EMPRESA & ASOCIADOS.", "C.C 0012345678001",
                ])
                self.assertEqual([line.text_content() for line in root[2]], [
                    "EL/LA TRABAJADOR/A", "PÉREZ  LÓPEZ ANA MARÍA", "C.C 0012345678",
                ])
                self.assertIn("o_ec_worker", root[2].classes)
                self.assertEqual(root[2][-1].get("class"), "o_ec_number")
                self.assertEqual(contract_print_parts(out), (body, signatures))

    def test_no_highlights_in_signature(self):
        src = "<p>" + "<br/>".join(self.rows) + "</p>"
        _, signatures = contract_print_parts(src)
        tree = html.fromstring(signatures)
        self.assertFalse(tree.xpath(".//mark | .//span | .//*[@bgcolor] | .//*[@style]"))
        self.assertNotIn("background", signatures)
        self.assertNotIn("____", signatures)

    def test_nested_blocks_and_long_name(self):
        name = "DE LA TORRE " * 5 + "ANA MARÍA"
        self.rows[2] = "<span>Empresa</span>" + "&nbsp;" * 75 + "<b>" + name + "</b>"
        content = '<p data-key="keep">Texto &amp; firma</p>' + "".join(
            "<p><span>" + row + "</span></p>" for row in self.rows
        ) + "<p><br/></p>"
        body, signatures = contract_print_parts(content)
        self.assertEqual(html.fromstring(body).text_content(), "Texto & firma")
        worker = html.fromstring(signatures)[2]
        self.assertEqual(worker[-2].text_content(), name)
        self.assertEqual(worker[-1].text_content(), "C.C 0012345678")

    def test_body_and_empty_company_id(self):
        self.rows[3] = "&nbsp;" * 100 + "0012345678"
        src = '<p>EL/LA TRABAJADOR/A con cédula 0012345678.<br><br>' + "<br>".join(self.rows) + "</p>"
        body, signatures = contract_print_parts(src)
        self.assertIn("EL/LA TRABAJADOR/A con cédula 0012345678.", body)
        self.assertEqual(signatures.count("0012345678"), 1)
        self.assertEqual(html.fromstring(signatures)[2][-1].text_content(), "C.C 0012345678")
        self.assertFalse(html.fromstring(signatures)[0].xpath('./div[@class="o_ec_number"]'))

    def test_labels_and_original_case_outside_signature(self):
        self.rows[2] = "Compañía del Río S.A." + "&nbsp;" * 45 + "Muñoz Ana Lucía"
        self.rows[3] = "RUC 0012345678001" + "&nbsp;" * 45 + "C.C 0012345678"
        src = "<p>Muñoz Ana Lucía, con cédula 0012345678.</p><p>" + "<br>".join(self.rows) + "</p>"
        body, signatures = contract_print_parts(src)
        self.assertIn("Muñoz Ana Lucía, con cédula 0012345678.", body)
        root = html.fromstring(signatures)
        self.assertEqual(root[0][-2].text_content(), "COMPAÑÍA DEL RÍO S.A.")
        self.assertEqual(root[0][-1].text_content(), "RUC 0012345678001")
        self.assertEqual(root[2][-2].text_content(), "MUÑOZ ANA LUCÍA")
        self.assertEqual(root[2][-1].text_content(), "C.C 0012345678")

    def test_do_not_replace_other_content(self):
        body = "<br>".join(self.rows)
        for src in (False, "", "<p>El empleador y el trabajador convienen...</p>",
                    "<table><tr><td>" + body + "</td></tr></table>",
                    body + '<img src="firma.png">', body + "<p>Anexo firmado</p>",
                    "<br>".join(self.rows[:-1])):
            text, signatures = contract_print_parts(src)
            self.assertFalse(signatures)
            if src:
                self.assertEqual(html.fromstring(src).text_content(), html.fromstring(text).text_content())

    def test_existing_signature_cells(self):
        src = ('<p>Última cláusula.</p><table border="1"><tr>'
               '<td>EL/LA EMPLEADOR/A<br/>Empresa A<br/>0043211234001</td><td>&nbsp;</td>'
               '<td>EL/LA TRABAJADOR/A<br/>NOMBRE DEL EMPLEADO<br/>0099881122</td>'
               '</tr></table><p>&nbsp;</p>')
        body, signatures = contract_print_parts(src)
        self.assertNotIn("<table", body + signatures)
        self.assertIn("Última cláusula.", body)
        self.assertEqual(html.fromstring(signatures)[2][-1].text_content(), "C.C 0099881122")

    def test_no_invented_data_for_standard_template(self):
        src = ('<p>Contrato</p><br/><table><tr><td>EMPLEADOR</td>'
               '<td></td><td>TRABAJADOR/A</td></tr></table>')
        body, signatures = contract_print_parts(src)
        self.assertNotIn("<table", body + signatures)
        self.assertEqual(html.fromstring(signatures).xpath('.//div[@class="o_ec_role"]/text()'),
                         ["EL/LA EMPLEADOR/A", "EL/LA TRABAJADOR/A"])
        self.assertNotIn("C.C", signatures)

    def test_top_spacing_and_body_alignment(self):
        src = ('<div><p><br/></p><p>&nbsp;</p><h2>CONTRATO ESPECIAL</h2>'
               '<br/><p><span>&nbsp;</span></p><p>Primera línea.<br/>Segunda línea.</p></div>')
        body, signatures = contract_print_parts(align_document(src, "justify"))
        self.assertFalse(signatures)
        tree = html.fromstring(body)
        self.assertEqual(len(tree.xpath(".//br")), 1)
        self.assertEqual(tree.xpath(".//h2/@class"), ["o_ec_print_title"])
        self.assertIn("text-align:center", tree.xpath(".//h2/@style")[0])
        self.assertIn("text-align: justify", tree.xpath(".//p/@style")[0])

    def test_table_with_images_and_subsequent_text_preserved(self):
        src = ('<table><tr><td>EMPLEADOR</td><td>TRABAJADOR/A</td></tr></table>')
        for text in (src + "<p>Información posterior.</p>", src.replace("EMPLEADOR", '<img src="firma"/>EMPLEADOR')):
            body, signatures = contract_print_parts(text)
            self.assertFalse(signatures)
            self.assertIn("<table>", body)
