"""Cliente de microser_db. Solo salud: el conector no ejecuta SQL por HTTP.

Solo se consulta con SINAC_USAR_SERVICIO_DB=1 (p. ej. en /health/).
Las lecturas/escrituras de negocio siguen por ORM o por microser_peticiones.
"""
import urllib.error
import urllib.request

from django.conf import settings


class ServicioDb:
    def __init__(self, *, url=None, timeout=None):
        self._url = (url if url is not None else settings.SERVICIO_DB_URL).rstrip('/')
        self._timeout = timeout if timeout is not None else settings.SERVICIO_DB_TIMEOUT

    def listo(self):
        if not self._url:
            return False
        try:
            with urllib.request.urlopen(self._url + '/ready', timeout=self._timeout) as respuesta:
                return 200 <= respuesta.status < 300
        except (urllib.error.URLError, TimeoutError, OSError):
            return False
