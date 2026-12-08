"""Validaciones de identificaciones ecuatorianas y consulta de existencia RUC al SRI."""
import re
import logging

import requests

_logger = logging.getLogger(__name__)


def valid_ecuador_cedula(value):
    value = value or ''
    if not re.fullmatch(r'[0-9]{10}', value):
        return False
    province = int(value[:2])
    if not (1 <= province <= 24 or province == 30):
        return False
    if int(value[2]) > 5:
        return False
    weights = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    total = 0
    for digit, weight in zip(value[:9], weights):
        product = int(digit) * weight
        total += product - 9 if product > 9 else product
    return ((10 - total % 10) % 10) == int(value[9])


def valid_ecuador_cedula_or_ruc(value):
    value = value or ''
    if len(value) == 10:
        return valid_ecuador_cedula(value)
    if not re.fullmatch(r'[0-9]{13}', value):
        return False
    province = int(value[:2])
    if not (1 <= province <= 24 or province == 30):
        return False
    kind = int(value[2])
    if kind <= 5:
        # Para persona natural, los primeros 10 dígitos son una cédula.
        return valid_ecuador_cedula(value[:10]) and int(value[10:]) > 0
    if kind == 6:
        # El SRI no exige módulo 11 para los nuevos RUC de sociedades.
        return int(value[9:]) > 0
    if kind == 9:
        return int(value[10:]) > 0
    return False


def valid_ecuador_mobile(value):
    return bool(re.fullmatch(r'[0-9]{10}', value or ''))


def valid_foreign_document(value):
    return bool(re.fullmatch(r'[0-9]{10}', value or ''))


def valid_ecuador_or_foreign_document(value):
    """Primero comprobar cédula ecuatoriana; en caso contrario, documento extranjero.

    El documento extranjero se valida solo por formato: 10 dígitos numéricos.
    No hay verificación de existencia ni de nacionalidad por servicios externos.
    """
    if valid_ecuador_cedula(value):
        return True
    return valid_foreign_document(value)


def valid_ruc_length(value):
    """Comprobar solamente 13 dígitos; el SRI determina si existe.

    No aplicar algoritmos de dígito verificador ni revisar estado tributario:
    un RUC suspendido, cerrado o pasivo también existe en el SRI.
    """
    return bool(re.fullmatch(r'[0-9]{13}', value or ''))


SRI_RUC_URL = (
    'https://srienlinea.sri.gob.ec/sri-catastro-sujeto-servicio-internet/'
    'rest/ConsolidadoContribuyente/existePorNumeroRuc'
)
SRI_RUC_DETAILS_URL = (
    'https://srienlinea.sri.gob.ec/sri-catastro-sujeto-servicio-internet/'
    'rest/ConsolidadoContribuyente/obtenerPorNumerosRuc'
)


def _sri_bool_response(payload, ruc):
    """Interpretar solo respuestas inequívocas del SRI, sin falsos positivos."""
    if payload is True or payload is False:
        return payload
    if isinstance(payload, str):
        if payload.strip().lower() in ('true', 'false'):
            return payload.strip().lower() == 'true'
        return None
    if isinstance(payload, dict):
        for key in ('existe', 'existeRuc', 'resultado'):
            value = payload.get(key)
            if value is True or value is False:
                return value
        return None
    return None


def _sri_details_exists(payload, ruc):
    """Consulta alternativa: exigir RUC exacto en la respuesta."""
    if isinstance(payload, list):
        return any(_sri_details_exists(row, ruc) is True for row in payload) if payload else False
    if isinstance(payload, dict):
        for key in ('numeroRuc', 'ruc', 'numeroIdentificacion'):
            if str(payload.get(key) or '') == ruc:
                return True
        return None
    return None


def check_ruc_in_sri(value):
    """Devuelve 'valid', 'invalid' o 'unavailable'. Verifica existencia, no estado.

    La API REST pertenece al servicio usado por el portal público del SRI,
    pero puede cambiar o restringir el acceso. Las fallas nunca se interpretan
    como 'RUC inexistente'. Sin verificación no se permite una solicitud nueva.
    """
    ruc = (value or '').strip()
    if not valid_ruc_length(ruc):
        return ('invalid', 'RUC inválido')

    headers = {'Accept': 'application/json', 'User-Agent': 'Odoo-Credito-CONEDERA/18'}
    endpoints = (
        (SRI_RUC_URL, {'numeroRuc': ruc}, _sri_bool_response),
        (SRI_RUC_DETAILS_URL, {'ruc': ruc}, _sri_details_exists),
    )
    for endpoint, params, reader in endpoints:
        try:
            response = requests.get(endpoint, params=params, headers=headers,
                                    timeout=(3.0, 5.0), allow_redirects=False)
            if response.status_code != 200:
                _logger.warning('Consulta RUC SRI: HTTP %s en %s', response.status_code, endpoint.rsplit('/', 1)[-1])
                continue
            if len(response.content) > 262144:
                continue
            payload = response.json()
            found = reader(payload, ruc)
            if found is True:
                return ('valid', 'RUC registrado en el SRI.')
            if found is False:
                return ('invalid', 'RUC inválido')
        except (requests.RequestException, ValueError, TypeError) as error:
            _logger.warning('No se pudo verificar RUC con SRI: %s', type(error).__name__)
    return ('unavailable', 'No fue posible verificar el RUC con el SRI en este momento. Revise su conexión o intente nuevamente más tarde.')


def valid_credit_identity(value, document_type):
    return ((document_type == 'cedula' and valid_ecuador_cedula(value)) or
            (document_type == 'ruc' and valid_ruc_length(value)) or
            (document_type == 'foreign' and valid_foreign_document(value)))
