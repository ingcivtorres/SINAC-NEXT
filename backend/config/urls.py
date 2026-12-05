from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from preregistro.seguridad import servir_media


def health(request):
    """Liveness siempre 200. Con banderas 1 informa listo de correos/db sin tumbar el health."""
    cuerpo = {'status': 'ok', 'service': 'sinac-backend'}
    if settings.SINAC_USAR_SERVICIO_DB:
        from preregistro.servicio_db import ServicioDb
        cuerpo['servicio_db'] = {'listo': ServicioDb().listo()}
    if settings.SINAC_USAR_SERVICIO_CORREOS:
        from preregistro.servicio_correos import ServicioCorreos
        cuerpo['servicio_correos'] = {'listo': ServicioCorreos().listo()}
    return JsonResponse(cuerpo)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', health),
    path('api/', include('preregistro.urls')),
    path('media/<path:ruta>', servir_media, name='media-firmada'),
]

handler400 = 'config.errores.error_400'
handler403 = 'config.errores.error_403'
handler404 = 'config.errores.error_404'
handler500 = 'config.errores.error_500'
