"""Escrituras de negocio por el microservicio de peticiones (una llamada por operación).

Solo se usan con SINAC_USAR_SERVICIO_DATOS=1. Con la bandera en 0 las vistas
siguen por el ORM (y Camunda donde aplique), que se conserva sin cambios.
"""
from django.conf import settings

from preregistro.servicio_datos import ServicioDatos


def usar_servicio_datos():
    return settings.SINAC_USAR_SERVICIO_DATOS


def usar_servicio_correos():
    return settings.SINAC_USAR_SERVICIO_CORREOS


def usar_servicio_db():
    return settings.SINAC_USAR_SERVICIO_DB


def aspirante_registrar(actor_id, *, usuario, email, nombre, apellido_paterno=None, password_hash=None):
    return ServicioDatos().ejecutar(
        'aspirante_registrar',
        actor_id=actor_id,
        usuario=usuario,
        email=email,
        nombre=nombre,
        apellido_paterno=apellido_paterno,
        password_hash=password_hash,
    )


def documento_revisar(actor, documento, *, revisado, comentario=None):
    return ServicioDatos().ejecutar(
        'documento_revisar',
        actor_id=actor.id,
        documento_id=documento.id,
        estado='revisado' if revisado else 'pendiente',
        comentario=comentario,
    )


def solicitud_academica_resolver(actor, solicitud, *, decision, comentario):
    return ServicioDatos().ejecutar(
        'solicitud_academica_resolver',
        actor_id=actor.id,
        solicitud_id=solicitud.id,
        decision=decision,
        comentario=comentario,
    )


def inscripcion_confirmar(actor, *, alumno_id, periodo_id, materia_ids):
    return ServicioDatos().ejecutar(
        'inscripcion_confirmar',
        actor_id=actor.id,
        alumno_id=alumno_id,
        periodo_id=periodo_id,
        materia_ids=materia_ids,
    )
