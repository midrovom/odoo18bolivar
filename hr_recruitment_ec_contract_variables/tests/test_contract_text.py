from datetime import date
from unittest import TestCase

from ..models.contract_text import days_to_text, duration_to_days, end_date_to_text, salary_to_text


class TestContractText(TestCase):
    def test_salary(self):
        self.assertEqual(salary_to_text(550), "QUINIENTOS CINCUENTA DÓLARES AMERICANOS DE LOS ESTADOS UNIDOS")
        self.assertEqual(salary_to_text(550.25), "QUINIENTOS CINCUENTA DÓLARES AMERICANOS DE LOS ESTADOS UNIDOS, 25/100")
        self.assertEqual(salary_to_text(1), "UN DÓLAR AMERICANO DE LOS ESTADOS UNIDOS")
        self.assertEqual(salary_to_text(1021), "MIL VEINTIÚN DÓLARES AMERICANOS DE LOS ESTADOS UNIDOS")
        self.assertEqual(salary_to_text(1000000), "UN MILLÓN DE DÓLARES AMERICANOS DE LOS ESTADOS UNIDOS")

    def test_end_date(self):
        self.assertEqual(end_date_to_text(date(2026, 12, 15)), "15 días del mes de DICIEMBRE del año 2026")
        self.assertEqual(end_date_to_text(date(2027, 12, 13)), "13 días del mes de DICIEMBRE del año 2027")
        self.assertEqual(end_date_to_text(None), "")

    def test_days(self):
        self.assertEqual(days_to_text(30), "30 días")
        self.assertEqual(days_to_text(duration_to_days(12)), "362 días")
        self.assertEqual(days_to_text(duration_to_days(3)), "90 días")
        self.assertEqual(days_to_text(duration_to_days(6)), "180 días")
        self.assertEqual(days_to_text(duration_to_days(0)), "0 días")
