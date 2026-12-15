"""Formatting helpers for the dynamic variables of Ecuadorian contracts."""
from decimal import Decimal, ROUND_HALF_UP


_MONTHS = (
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO",
    "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
)
_SMALL = (
    "CERO", "UN", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE",
    "OCHO", "NUEVE", "DIEZ", "ONCE", "DOCE", "TRECE", "CATORCE", "QUINCE",
    "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE", "VEINTE",
    "VEINTIÚN", "VEINTIDÓS", "VEINTITRÉS", "VEINTICUATRO", "VEINTICINCO",
    "VEINTISÉIS", "VEINTISIETE", "VEINTIOCHO", "VEINTINUEVE",
)
_TENS = ("", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA",
         "SETENTA", "OCHENTA", "NOVENTA")
_HUNDREDS = ("", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS",
             "QUINIENTOS", "SEISCIENTOS", "SETECIENTOS", "OCHOCIENTOS", "NOVECIENTOS")


def _integer_words(number):
    """Spanish cardinal in masculine form, as required before dollars."""
    if number < 0:
        return "MENOS " + _integer_words(-number)
    if number < 30:
        return _SMALL[number]
    if number < 100:
        tens, units = divmod(number, 10)
        return _TENS[tens] + (" Y " + _SMALL[units] if units else "")
    if number == 100:
        return "CIEN"
    if number < 1000:
        hundreds, rest = divmod(number, 100)
        return _HUNDREDS[hundreds] + (" " + _integer_words(rest) if rest else "")
    for scale, singular, plural in (
        (10**12, "UN BILLÓN", "BILLONES"),
        (10**6, "UN MILLÓN", "MILLONES"),
        (1000, "MIL", "MIL"),
    ):
        if number >= scale:
            count, rest = divmod(number, scale)
            prefix = singular if count == 1 else _integer_words(count) + " " + plural
            return prefix + (" " + _integer_words(rest) if rest else "")


def _salary_parts(value):
    """Round once to currency precision, keeping both parts consistent."""
    amount = Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    dollars, cents = divmod(int(abs(amount) * 100), 100)
    return amount, dollars, cents


def salary_integer_text(value):
    amount, dollars, _ = _salary_parts(value)
    return ("-" if amount < 0 else "") + str(dollars)


def salary_cents_text(value):
    _, _, cents = _salary_parts(value)
    return "%02d/100" % cents


def salary_to_text(value):
    amount, dollars, _ = _salary_parts(value)
    words = _integer_words(dollars)
    if amount < 0:
        words = "MENOS " + words
    if dollars == 1:
        suffix = "DÓLAR AMERICANO DE LOS ESTADOS UNIDOS"
    else:
        suffix = "DÓLARES AMERICANOS DE LOS ESTADOS UNIDOS"
        if dollars and dollars % 10**6 == 0:
            suffix = "DE " + suffix
    return words + " " + suffix


def end_date_to_text(value):
    if not value:
        return ""
    return "%02d %s del mes de %s del año %d" % (
        value.day, "día" if value.day == 1 else "días", _MONTHS[value.month - 1], value.year,
    )


def days_to_text(days):
    return "%d %s" % (days, "día" if days == 1 else "días")


def duration_to_days(months):
    """Document-only equivalence: 12 months = 362 days, others = 30/month."""
    return 362 if months == 12 else months * 30
