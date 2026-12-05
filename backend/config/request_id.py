"""Id de petición (X-Request-ID): se recibe de Nginx o se crea, va en cada log y en la respuesta."""
import logging
import re
import uuid
from contextvars import ContextVar

CABECERA = 'X-Request-ID'
_VALIDO = re.compile(r'^[A-Za-z0-9._:-]{1,128}$')

request_id_actual: ContextVar[str | None] = ContextVar('request_id', default=None)


class RequestIdFilter(logging.Filter):
    """Inyecta request_id en cada registro de log (o '-' si no hay petición)."""

    def filter(self, record):
        record.request_id = request_id_actual.get() or '-'
        return True


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        recibido = request.headers.get(CABECERA, '')
        request_id = recibido if _VALIDO.match(recibido) else uuid.uuid4().hex
        request.request_id = request_id
        token = request_id_actual.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_actual.reset(token)
        response[CABECERA] = request_id
        return response
