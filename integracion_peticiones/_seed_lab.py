"""Semilla lab Fase A — no es parte del producto."""
from django.core.files.base import ContentFile

from preregistro.models import Aspirante, DocumentoAspirante, SolicitudAcademica
from preregistro.tests_seguridad import crear_usuario

coord = Aspirante.objects.filter(usuario='LABCOORD').first()
if not coord:
    coord = crear_usuario('LABCOORD', rol='coordinacion')
coord.set_password('Segura2026x')
coord.save()

asp = Aspirante.objects.filter(usuario='LABASP01').first()
if not asp:
    asp = crear_usuario('LABASP01')

alumno = Aspirante.objects.filter(usuario='LABALU01').first()
if not alumno:
    alumno = crear_usuario('LABALU01', rol='alumno')

doc = DocumentoAspirante.objects.filter(aspirante=asp, tipo='cv').first()
if not doc:
    doc = DocumentoAspirante(
        aspirante=asp, tipo='cv', nombre_original='cv.pdf', tamano=8, revisado=False,
    )
    doc.archivo.save('cv.pdf', ContentFile(b'%PDF-1.4'), save=True)
else:
    doc.revisado = False
    doc.revisado_en = None
    doc.save(update_fields=['revisado', 'revisado_en', 'updated_at'])

sol = SolicitudAcademica.objects.filter(aspirante=alumno, tipo='ajuste_materias', estado='pendiente').first()
if not sol:
    sol = SolicitudAcademica.objects.create(
        aspirante=alumno,
        tipo='ajuste_materias',
        comentario='Necesito ajustar mi carga académica de este periodo.',
        estado='pendiente',
    )

print(f'coord_id={coord.id} doc_id={doc.id} sol_id={sol.id} revisado={doc.revisado}')
