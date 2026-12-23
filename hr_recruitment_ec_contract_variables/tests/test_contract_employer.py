from types import SimpleNamespace as Obj
from unittest import TestCase

from markupsafe import Markup

from ..models.contract_employer import employer_keys, employer_values, insert_employer


class TestContractEmployer(TestCase):
    def setUp(self):
        self.affiliate = Obj(
            name="Empresa A & B", ruc="0012345678901",
        )
        self.company = Obj(name="Organización B", vat="0000000000002",
                           partner_id=Obj(vat="0000000000003"))
        self.employee = Obj(company_config_id=self.affiliate, company_id=self.company)

    def test_opening_and_signatures(self):
        source = Markup(
            "<p>{{EMPRESA_NOMBRE}}}con RUC {{EMPRESA_RUC}}</p>"
            "<p>{{ EMPRESA_NOMBRE }} / {{EMPRESA_RUC}}</p>{{SALARIO}}"
        )
        output = insert_employer(source, self.employee, employer_keys(source))
        self.assertIsInstance(output, Markup)
        self.assertEqual(
            output, "<p>Empresa A &amp; B con RUC 0012345678901</p>"
            "<p>Empresa A &amp; B / 0012345678901</p>{{SALARIO}}"
        )

    def test_native_company_only_when_unaffiliated(self):
        self.employee.company_config_id = False
        values = employer_values(self.employee)
        self.assertEqual(values["EMPRESA_NOMBRE"], self.company.name)
        self.assertEqual(values["EMPRESA_RUC"], self.company.vat)
        self.company.vat = False
        self.assertEqual(employer_values(self.employee)["EMPRESA_RUC"],
                         self.company.partner_id.vat)

    def test_no_mixed_identities(self):
        self.affiliate.ruc = False
        self.assertEqual(employer_values(self.employee)["EMPRESA_RUC"], "")
        self.assertEqual(employer_values(self.employee)["EMPRESA_NOMBRE"], self.affiliate.name)
        self.employee.company_config_id = self.employee.company_id = False
        self.assertFalse(any(employer_values(self.employee).values()))
        self.assertFalse(any(employer_values(False).values()))

    def test_scope(self):
        other = "{{REPRESENTANTE_LEGAL}} {{EMPRESA_SUCURSAL_CIUDAD}} {{CIUDAD}} {{CARGO}}"
        self.assertEqual(employer_keys(other), set())
        html = "{{EMPRESA_NOMBRE}} " + other
        self.assertEqual(insert_employer(html, self.employee, employer_keys(html)),
                         "Empresa A &amp; B " + other)

    def test_unrelated_text_and_inactive_variables(self):
        source = "False {{EMPRESA_NOMBRE}} {{EMPRESA_RUC}} {{CIUDAD}}"
        self.affiliate.name = "<X>{{SALARIO}}"
        self.assertEqual(
            insert_employer(source, self.employee, {"EMPRESA_NOMBRE"}),
            "False &lt;X&gt;&#123;&#123;SALARIO}} {{EMPRESA_RUC}} {{CIUDAD}}",
        )

    def test_assigned_branch_only(self):
        other = Obj(name="Centro")
        selected = Obj(name="Norte & Sur")
        self.affiliate.sucursal_ids = [other, selected]
        self.employee.sucursal_id = selected
        source = Markup("<p>{{EMPRESA_SUCURSAL_NOMBRE}} / {{ EMPRESA_SUCURSAL_NOMBRE }}</p>")
        output = insert_employer(source, self.employee, employer_keys(source))
        self.assertIsInstance(output, Markup)
        self.assertEqual(output, "<p>Norte &amp; Sur / Norte &amp; Sur</p>")

    def test_missing_branch_even_with_one_company_branch(self):
        self.affiliate.sucursal_ids = [Obj(name="Centro")]
        self.employee.sucursal_id = False
        source = "<p>{{EMPRESA_SUCURSAL_NOMBRE}}</p>"
        for employee in (self.employee, False, Obj(sucursal_id=Obj(name=False))):
            self.assertEqual(insert_employer(source, employee, employer_keys(source)), "<p></p>")

    def test_branch_does_not_override_other_variables(self):
        self.employee.sucursal_id = Obj(name="<Norte> {{SALARIO}}")
        source = "{{EMPRESA_SUCURSAL_NOMBRE}} / {{EMPRESA_SUCURSAL_DIRECCION}} / {{EMPRESA_SUCURSAL_CIUDAD}}"
        self.assertEqual(employer_keys(source), {"EMPRESA_SUCURSAL_NOMBRE"})
        self.assertEqual(insert_employer(source, self.employee, set()), source)
        self.assertEqual(
            insert_employer(source, self.employee, employer_keys(source)),
            "&lt;Norte&gt; &#123;&#123;SALARIO}} / {{EMPRESA_SUCURSAL_DIRECCION}} / {{EMPRESA_SUCURSAL_CIUDAD}}",
        )
