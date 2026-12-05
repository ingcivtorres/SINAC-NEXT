"""Contrato general de errores (errores_frontend.json): el frontend decide por category."""
import logging

from django.conf import settings
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger('django.request')

CATEGORIA_POR_ESTADO = {
    400: 'VALIDACION',
    401: 'NO_AUTENTICADO',
    403: 'SIN_PERMISO',
    404: 'NO_ENCONTRADO',
    409: 'CONFLICTO',
    422: 'VALIDACION',
    429: 'LIMITE',
    502: 'NO_DISPONIBLE',
    503: 'NO_DISPONIBLE',
    504: 'NO_DISPONIBLE',
}

_CAMPOS_GENERALES = {'detail', 'non_field_errors', 'status', 'error', 'codigo', 'mensaje'}

CODIGO_POR_ESTADO = {
    400: 'DATOS_INVALIDOS',
    401: 'NOT_AUTHENTICATED',
    403: 'PERMISSION_DENIED',
    404: 'NOT_FOUND',
    405: 'METHOD_NOT_ALLOWED',
    409: 'CONFLICTO',
    429: 'THROTTLED',
}


def categoria_error(status_code):
    if status_code in CATEGORIA_POR_ESTADO:
        return CATEGORIA_POR_ESTADO[status_code]
    return 'INTERNO' if status_code >= 500 else 'VALIDACION'


def _texto(valor):
    if isinstance(valor, (list, tuple)):
        return ' '.join(_texto(v) for v in valor if v not in (None, ''))
    if isinstance(valor, dict):
        return ' '.join(_texto(v) for v in valor.values())
    return str(valor)


def _codigo(exc, status_code):
    if exc is None:
        if status_code >= 500:
            return 'ERROR_INTERNO_NO_CONTROLADO'
        return CODIGO_POR_ESTADO.get(status_code, 'ERROR')
    propio = exc.get_codes() if isinstance(exc, exceptions.APIException) else None
    if isinstance(propio, list) and len(propio) == 1:
        propio = propio[0]
    if isinstance(propio, str) and propio != getattr(exc, 'default_code', None):
        return propio.upper()
    if isinstance(exc, exceptions.ValidationError):
        return 'DATOS_INVALIDOS'
    codigo = getattr(exc, 'default_code', None)
    if codigo:
        return str(codigo).upper()
    return 'ERROR_INTERNO_NO_CONTROLADO' if status_code >= 500 else 'ERROR'


def _detalles(exc, data):
    detalles = {}
    if isinstance(data, dict):
        errores = [
            {'loc': [campo], 'msg': _texto(mensajes)}
            for campo, mensajes in data.items()
            if campo not in _CAMPOS_GENERALES
        ]
        if errores:
            detalles['errors'] = errores
            if len(errores) == 1:
                detalles['campo'] = errores[0]['loc'][0]
    espera = getattr(exc, 'wait', None)
    if espera:
        detalles['espera_segundos'] = int(espera)
    return detalles


def _referencia(detalles, status_code):
    if status_code >= 500:
        from config.request_id import request_id_actual
        referencia = request_id_actual.get()
        if referencia:
            detalles['referencia'] = referencia
    return detalles


def _mensaje(data, detalles, mensaje_legacy=None):
    if mensaje_legacy:
        return mensaje_legacy
    if isinstance(data, dict):
        if 'detail' in data:
            return _texto(data['detail'])
        if 'non_field_errors' in data:
            return _texto(data['non_field_errors'])
        if len(detalles.get('errors', [])) == 1:
            return detalles['errors'][0]['msg']
        return 'Revisa los datos marcados.'
    return _texto(data)


def _ya_tiene_contrato(data):
    return (
        isinstance(data, dict)
        and isinstance(data.get('error'), dict)
        and 'category' in data['error']
    )


def con_contrato(response, exc):
    """Agrega status y error al cuerpo; conserva detail y el mensaje legado de SINAC."""
    data = response.data
    if _ya_tiene_contrato(data):
        return response

    cuerpo = dict(data) if isinstance(data, dict) else {'detail': data}
    mensaje_legacy = None
    if isinstance(cuerpo.get('error'), str):
        mensaje_legacy = cuerpo['error']
        if 'detail' not in cuerpo or cuerpo.get('detail') in (None, ''):
            cuerpo['detail'] = mensaje_legacy

    detalles = _referencia(_detalles(exc, data), response.status_code)
    mensaje = _mensaje(cuerpo, detalles, mensaje_legacy)
    cuerpo['status'] = 'error'
    cuerpo['error'] = {
        'code': _codigo(exc, response.status_code),
        'category': categoria_error(response.status_code),
        'message': mensaje,
        'details': detalles,
    }
    if 'detail' not in cuerpo or cuerpo.get('detail') in (None, ''):
        cuerpo['detail'] = mensaje
    response.data = cuerpo
    return response


class ContratoErroresMiddleware:
    """Completa el contrato en errores que una vista devuelve con Response(..., status≥400)
    sin lanzar excepción. Va al inicio de MIDDLEWARE para ver la respuesta al final."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            isinstance(response, Response)
            and response.status_code >= 400
            and not _ya_tiene_contrato(getattr(response, 'data', None))
        ):
            con_contrato(response, None)
            response._is_rendered = False
            response.render()
        return response


def api_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is not None:
        return con_contrato(response, exc)

    if settings.DEBUG:
        return None

    request = context.get('request')
    logger.exception(
        'Unhandled API exception',
        extra={'event': 'api.unhandled_exception', 'path': getattr(request, 'path', '')},
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return con_contrato(
        Response(
            {'detail': 'Error interno del servidor.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        ),
        exc,
    )
