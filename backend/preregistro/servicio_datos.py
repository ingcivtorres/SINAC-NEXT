"""Cliente del microservicio de peticiones (microser_peticiones).

Una operación = una palabra clave = una función sinac.pkg_* = una llamada = una
transacción. SINAC no manda SQL ni credenciales: manda la palabra clave y sus
parámetros con el token de servicio. Catálogo: operaciones_sinac.json.
Solo se usa con SINAC_USAR_SERVICIO_DATOS=1.
"""
import json
import logging
import re
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from rest_framework import exceptions, status

from config.request_id import request_id_actual

logger = logging.getLogger(__name__)

ENTRADAS = {
    'aspirante_registrar': frozenset({
        'actor_id', 'usuario', 'email', 'nombre', 'apellido_paterno', 'password_hash',
    }),
    'documento_revisar': frozenset({
        'actor_id', 'documento_id', 'estado', 'comentario',
    }),
    'solicitud_academica_resolver': frozenset({
        'actor_id', 'solicitud_id', 'decision', 'comentario',
    }),
    'inscripcion_confirmar': frozenset({
        'actor_id', 'alumno_id', 'periodo_id', 'materia_ids',
    }),
}
_PALABRA_CLAVE = re.compile(r'^[A-Z][A-Z0-9_]{0,63}$')


class CatalogoInvalidoError(ValueError):
    """El catálogo de operaciones no se puede usar tal como está."""


class ServicioDatosNoDisponible(exceptions.APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'El servicio de datos no está disponible.'
    default_code = 'SERVICIO_DATOS_NO_DISPONIBLE'


class ConflictoDatos(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'El registro fue modificado por otra operación; intente de nuevo.'
    default_code = 'CONFLICTO'


class ErrorPersistencia(exceptions.APIException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = 'No se pudo guardar la información.'
    default_code = 'ERROR_PERSISTENCIA'


def validar_catalogo(datos, nombre='catálogo'):
    operaciones = datos.get('operaciones')
    if not isinstance(operaciones, dict):
        raise CatalogoInvalidoError(f"{nombre}: falta el bloque 'operaciones'.")
    faltan = sorted(set(ENTRADAS) - set(operaciones))
    if faltan:
        raise CatalogoInvalidoError(f"{nombre}: faltan operaciones {', '.join(faltan)}.")
    for clave, operacion in operaciones.items():
        if clave not in ENTRADAS:
            continue
        if not _PALABRA_CLAVE.match(str(operacion.get('palabraClave') or '')):
            raise CatalogoInvalidoError(f'{nombre}: {clave} no tiene una palabraClave válida.')
        parametros = operacion.get('parametros')
        if not isinstance(parametros, list) or 'actor_id' not in parametros:
            raise CatalogoInvalidoError(f'{nombre}: {clave} debe listar sus parámetros, incluido actor_id.')
        sobran = set(parametros) - ENTRADAS[clave]
        if sobran:
            raise CatalogoInvalidoError(f'{nombre}: {clave} pide {sorted(sobran)}, que SINAC no entrega.')


@lru_cache(maxsize=8)
def cargar_catalogo(ruta):
    archivo = Path(ruta)
    try:
        datos = json.loads(archivo.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogoInvalidoError(f'No se pudo leer el catálogo {archivo}: {error}') from error
    validar_catalogo(datos, archivo.name)
    return datos


class ServicioDatos:
    def __init__(self, *, url=None, ruta=None, token=None, catalogo=None, timeout=None):
        self._url = (url or settings.SERVICIO_DATOS_URL).rstrip('/')
        self._ruta = '/' + (ruta or settings.SERVICIO_DATOS_RUTA).lstrip('/')
        self._token = token or settings.SERVICIO_DATOS_TOKEN
        self._timeout = timeout or settings.SERVICIO_DATOS_TIMEOUT
        if isinstance(catalogo, dict):
            validar_catalogo(catalogo)
            self._catalogo = catalogo
        else:
            self._catalogo = cargar_catalogo(str(catalogo or settings.SERVICIO_DATOS_CATALOGO))
        if not self._url:
            raise CatalogoInvalidoError('SERVICIO_DATOS_URL está vacío.')
        if not self._token:
            raise CatalogoInvalidoError('SERVICIO_DATOS_TOKEN está vacío.')

    def ejecutar(self, operacion, **valores):
        """Llama la palabra clave de la operación y devuelve `datos` (el JSON de la función)."""
        definicion = self._catalogo['operaciones'][operacion]
        parametros = {}
        for nombre in definicion['parametros']:
            valor = valores.get(nombre)
            if valor is None or valor == '':
                continue
            parametros[nombre] = list(valor) if isinstance(valor, tuple) else valor
        return self._post(definicion['palabraClave'], parametros).get('datos')

    def _post(self, palabra_clave, parametros):
        encabezados = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'X-Service-Token': self._token,
        }
        id_peticion = request_id_actual.get()
        if id_peticion:
            encabezados['X-Request-Id'] = id_peticion
        peticion = urllib.request.Request(
            self._url + self._ruta,
            data=json.dumps({'palabraClave': palabra_clave, 'parametros': parametros}).encode('utf-8'),
            headers=encabezados,
            method='POST',
        )
        try:
            with urllib.request.urlopen(peticion, timeout=self._timeout) as respuesta:
                cuerpo = json.loads(respuesta.read().decode('utf-8'))
        except urllib.error.HTTPError as error:
            elevar(error.code, _leer_error(error.read()), palabra_clave)
        except (urllib.error.URLError, TimeoutError) as error:
            raise ServicioDatosNoDisponible() from error
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ErrorPersistencia('El servicio de datos devolvió una respuesta ilegible.') from error
        if not isinstance(cuerpo, dict) or cuerpo.get('exito') is not True:
            elevar(500, (cuerpo or {}).get('error') if isinstance(cuerpo, dict) else None, palabra_clave)
        return cuerpo


def _leer_error(bruto):
    try:
        cuerpo = json.loads(bruto.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    error = cuerpo.get('error') if isinstance(cuerpo, dict) else None
    return error if isinstance(error, dict) else {}


def elevar(estado_http, error, palabra_clave=''):
    """Traduce el error del microservicio a un error de DRF (y de ahí a su categoría)."""
    error = error or {}
    codigo = str(error.get('codigo') or '')
    codigo_negocio = error.get('codigoNegocio') or None
    mensaje = str(error.get('mensaje') or '') or None

    if estado_http == 400 and codigo == 'Validacion':
        detalles = error.get('detalles')
        if isinstance(detalles, dict) and detalles:
            raise exceptions.ValidationError({campo: [texto] for campo, texto in detalles.items()})
        raise exceptions.ValidationError(
            mensaje or 'Los datos enviados no son válidos.', code=codigo_negocio or 'DATOS_INVALIDOS',
        )
    if estado_http == 403:
        raise exceptions.PermissionDenied(mensaje, code=codigo_negocio)
    if estado_http == 404 and codigo == 'NoEncontrado':
        raise exceptions.NotFound(mensaje, code=codigo_negocio)
    if estado_http == 409:
        raise ConflictoDatos(mensaje, code=codigo_negocio)
    if estado_http in (502, 503, 504):
        raise ServicioDatosNoDisponible()
    logger.error(
        'Servicio de datos: %s %s en %s', estado_http, codigo or 'sin código', palabra_clave,
    )
    raise ErrorPersistencia()
