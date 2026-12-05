"""Cliente de microser_correos (SMTP vía HTTP).

Solo se usa con SINAC_USAR_SERVICIO_CORREOS=1. Con la bandera en 0 Django
sigue con EMAIL_* / send_mail (comportamiento actual).
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from rest_framework import exceptions, status

from config.request_id import request_id_actual

logger = logging.getLogger(__name__)


class ServicioCorreosNoDisponible(exceptions.APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'El servicio de correo no está disponible.'
    default_code = 'SERVICIO_CORREOS_NO_DISPONIBLE'


class ErrorCorreo(exceptions.APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = 'No se pudo enviar el correo.'
    default_code = 'ERROR_CORREO'


class ServicioCorreos:
    def __init__(
        self,
        *,
        url=None,
        api_key=None,
        institucion=None,
        usuario=None,
        password=None,
        timeout=None,
    ):
        self._url = (url if url is not None else settings.SERVICIO_CORREOS_URL).rstrip('/')
        self._api_key = api_key if api_key is not None else settings.SERVICIO_CORREOS_API_KEY
        self._institucion = institucion if institucion is not None else settings.SERVICIO_CORREOS_INSTITUCION
        self._usuario = usuario if usuario is not None else settings.SERVICIO_CORREOS_USUARIO
        self._password = password if password is not None else settings.SERVICIO_CORREOS_PASSWORD
        self._timeout = timeout if timeout is not None else settings.SERVICIO_CORREOS_TIMEOUT

    @property
    def configurado_para_enviar(self):
        return bool(self._url and self._api_key and self._usuario and self._password)

    def listo(self):
        if not self._url:
            return False
        try:
            with urllib.request.urlopen(self._url + '/health/ready', timeout=self._timeout) as respuesta:
                return 200 <= respuesta.status < 300
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    def enviar(self, *, destinatarios, asunto, cuerpo):
        if not self.configurado_para_enviar:
            raise ServicioCorreosNoDisponible('Faltan credenciales del servicio de correo.')
        self._post(
            '/api/v1/email/send',
            {
                'credentials': {
                    'institution': self._institucion,
                    'username': self._usuario,
                    'password': self._password,
                },
                'recipients': list(destinatarios),
                'subject': asunto,
                'body': cuerpo,
            },
            esperados=(202,),
        )

    def _post(self, ruta, cuerpo, *, esperados):
        encabezados = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-API-Key': self._api_key,
        }
        id_peticion = request_id_actual.get()
        if id_peticion:
            encabezados['X-Request-ID'] = id_peticion
        peticion = urllib.request.Request(
            self._url + ruta,
            data=json.dumps(cuerpo).encode('utf-8'),
            headers=encabezados,
            method='POST',
        )
        try:
            with urllib.request.urlopen(peticion, timeout=self._timeout) as respuesta:
                estado = respuesta.status
                bruto = respuesta.read()
        except urllib.error.HTTPError as error:
            if error.code in (503, 504):
                raise ServicioCorreosNoDisponible() from error
            logger.error('Servicio de correos: HTTP %s', error.code)
            raise ErrorCorreo() from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ServicioCorreosNoDisponible() from error
        if estado not in esperados:
            logger.error('Servicio de correos: respuesta inesperada %s', estado)
            raise ErrorCorreo()
        if not bruto:
            return {}
        try:
            datos = json.loads(bruto.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ErrorCorreo('Respuesta del servicio de correo ilegible.') from error
        return datos if isinstance(datos, dict) else {}
