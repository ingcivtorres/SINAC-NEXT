-- =====================================================================
-- Paquetes SINAC para microser_peticiones (laboratorio / Fase A).
-- Alineado con operaciones_sinac.json y paquetes.sinac.json.
-- Escribe tablas Django (esquema public) tras `manage.py migrate`.
--
-- Errores de negocio (traducidos a HTTP por el microservicio):
--   P0400 validación · P0403 permiso · P0404 no encontrado · P0409 conflicto
--
-- LAB: hasta que el equipo de microservicios entregue el SQL oficial.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS sinac;

CREATE OR REPLACE FUNCTION sinac._fallar(
  p_codigo text, p_mensaje text, p_codigo_negocio text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION USING ERRCODE = p_codigo, MESSAGE = p_mensaje, DETAIL = p_codigo_negocio;
END $$;

CREATE OR REPLACE FUNCTION sinac._actor(p_actor_id bigint)
RETURNS public.preregistro_aspirante LANGUAGE plpgsql STABLE AS $$
DECLARE
  v public.preregistro_aspirante;
BEGIN
  SELECT * INTO v FROM public.preregistro_aspirante WHERE id = p_actor_id AND is_active;
  IF NOT FOUND THEN
    PERFORM sinac._fallar('P0403', 'Usuario actor inexistente o inactivo.', 'ACTOR_INACTIVO');
  END IF;
  RETURN v;
END $$;

-- ---------------------------------------------------------------------
-- ASPIRANTE_REGISTRAR
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sinac.pkg_aspirante_registrar(
  p_actor_id bigint,
  p_usuario text,
  p_email text,
  p_nombre text,
  p_apellido_paterno text DEFAULT NULL,
  p_password_hash text DEFAULT NULL
) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  v_actor public.preregistro_aspirante;
  v_usuario text := upper(btrim(coalesce(p_usuario, '')));
  v_email text := lower(btrim(coalesce(p_email, '')));
  v_nombre text := btrim(coalesce(p_nombre, ''));
  v_apellido text := btrim(coalesce(p_apellido_paterno, ''));
  v_password text := coalesce(nullif(btrim(p_password_hash), ''), '!');
  v_id bigint;
  v_curp text;
BEGIN
  v_actor := sinac._actor(p_actor_id);
  IF v_actor.rol NOT IN ('administrador', 'admin', 'coordinacion') THEN
    PERFORM sinac._fallar('P0403', 'Solo coordinación o administración pueden registrar aspirantes.', 'ACCESO_DENEGADO');
  END IF;
  IF v_usuario = '' OR v_email = '' OR v_nombre = '' THEN
    PERFORM sinac._fallar('P0400', 'usuario, email y nombre son obligatorios.', 'REGISTRO_DATOS_INVALIDOS');
  END IF;
  IF length(v_usuario) > 20 THEN
    PERFORM sinac._fallar('P0400', 'usuario demasiado largo.', 'REGISTRO_DATOS_INVALIDOS');
  END IF;
  IF EXISTS (SELECT 1 FROM public.preregistro_aspirante WHERE usuario = v_usuario OR correo = v_email) THEN
    PERFORM sinac._fallar('P0409', 'Ya existe un aspirante con ese usuario o correo.', 'ERROR_PERSISTENCIA');
  END IF;

  IF v_apellido <> '' THEN
    v_nombre := v_nombre || ' ' || v_apellido;
  END IF;
  v_curp := 'LAB' || lpad((extract(epoch from clock_timestamp())::bigint % 100000000000)::text, 15, '0');
  v_curp := left(v_curp, 18);

  INSERT INTO public.preregistro_aspirante (
    password, last_login, is_superuser, usuario, nombre, curp, correo, telefono,
    nacimiento, estado_actual, municipio_actual, direccion_actual,
    estado_permanente, municipio_permanente, direccion_permanente,
    nombre_familiar, parentesco, telefono_familiar, ultimo_grado, institucion,
    promedio, idiomas, publicaciones, apoyos, experiencia,
    unidad, departamento, seccion, programa, modalidad, tutor_propuesto, comentarios,
    business_key, proceso_estado, is_active, is_staff, created_at, updated_at,
    camunda_instance_id, rol,
    fecha_examen_admision, fecha_entrevista, fecha_inicio_curso_propedeutico,
    curso_propedeutico_nota, curso_propedeutico_aprobado, apoyo_solicitado, apoyo_autorizado,
    banco_apoyo, clabe_interbancaria, solicitud_apoyo_fecha, profile_photo, matricula,
    director_tesis_id, numero_periodo_actual, especialidad, lineas_declaradas
  ) VALUES (
    v_password, NULL, false, v_usuario, v_nombre, v_curp, v_email, '',
    NULL, '', '', '',
    '', '', '',
    '', '', '', '', '',
    NULL, '', '', '', '',
    '', '', '', '', '', '', '',
    'LAB-' || v_usuario, 'pendiente', true, false, now(), now(),
    '', 'aspirante',
    NULL, NULL, NULL,
    NULL, false, false, false,
    '', '', NULL, NULL, NULL,
    NULL, NULL, '', ''
  )
  RETURNING id INTO v_id;

  RETURN jsonb_build_object('id', v_id, 'usuario', v_usuario, 'correo', v_email);
END $$;

-- ---------------------------------------------------------------------
-- DOCUMENTO_REVISAR  (primera ola)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sinac.pkg_documento_revisar(
  p_actor_id bigint,
  p_documento_id bigint,
  p_estado text,
  p_comentario text DEFAULT NULL
) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  v_actor public.preregistro_aspirante;
  v_estado text := lower(btrim(coalesce(p_estado, '')));
  v_revisado boolean;
  v_id bigint;
  v_aspirante_id bigint;
BEGIN
  v_actor := sinac._actor(p_actor_id);
  IF v_actor.rol NOT IN ('coordinacion', 'administrador', 'admin') THEN
    PERFORM sinac._fallar('P0403', 'Solo coordinación puede revisar documentos.', 'ACCESO_DENEGADO');
  END IF;
  IF v_estado NOT IN ('revisado', 'pendiente') THEN
    PERFORM sinac._fallar('P0400', 'estado debe ser revisado o pendiente.', 'ESTADO_DOCUMENTO_INVALIDO');
  END IF;
  v_revisado := (v_estado = 'revisado');

  UPDATE public.preregistro_documentoaspirante d
  SET
    revisado = v_revisado,
    revisado_en = CASE WHEN v_revisado THEN now() ELSE NULL END,
    updated_at = now()
  WHERE d.id = p_documento_id
  RETURNING d.id, d.aspirante_id INTO v_id, v_aspirante_id;

  IF v_id IS NULL THEN
    PERFORM sinac._fallar('P0404', 'Documento no encontrado.', 'DOCUMENTO_NO_ENCONTRADO');
  END IF;

  RETURN jsonb_build_object(
    'id', v_id,
    'aspirante_id', v_aspirante_id,
    'revisado', v_revisado,
    'comentario', nullif(btrim(coalesce(p_comentario, '')), '')
  );
END $$;

-- ---------------------------------------------------------------------
-- SOLICITUD_ACADEMICA_RESOLVER  (primera ola)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sinac.pkg_solicitud_academica_resolver(
  p_actor_id bigint,
  p_solicitud_id bigint,
  p_decision text,
  p_comentario text
) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  v_actor public.preregistro_aspirante;
  v_decision text := lower(btrim(coalesce(p_decision, '')));
  v_comentario text := btrim(coalesce(p_comentario, ''));
  v_id bigint;
  v_estado_prev text;
BEGIN
  v_actor := sinac._actor(p_actor_id);
  IF v_actor.rol NOT IN (
    'coordinacion', 'administrador', 'admin', 'servicios', 'servicios_escolares'
  ) THEN
    PERFORM sinac._fallar('P0403', 'Sin permiso para resolver solicitudes académicas.', 'ACCESO_DENEGADO');
  END IF;
  IF v_decision NOT IN ('aceptado', 'rechazado') THEN
    PERFORM sinac._fallar('P0400', 'decision debe ser aceptado o rechazado.', 'ESTADO_SOLICITUD_INVALIDO');
  END IF;
  IF length(v_comentario) < 5 THEN
    PERFORM sinac._fallar('P0400', 'comentario demasiado corto.', 'SOLICITUD_DATOS_INVALIDOS');
  END IF;

  SELECT estado INTO v_estado_prev
  FROM public.preregistro_solicitudacademica
  WHERE id = p_solicitud_id
  FOR UPDATE;

  IF NOT FOUND THEN
    PERFORM sinac._fallar('P0404', 'Solicitud académica no encontrada.', 'SOLICITUD_NO_ENCONTRADA');
  END IF;
  IF v_estado_prev <> 'pendiente' THEN
    PERFORM sinac._fallar('P0409', 'La solicitud ya fue resuelta.', 'CONFLICTO_ESTADO');
  END IF;

  UPDATE public.preregistro_solicitudacademica
  SET
    estado = v_decision,
    respuesta_revision = v_comentario,
    resuelta_por_id = p_actor_id,
    updated_at = now()
  WHERE id = p_solicitud_id
  RETURNING id INTO v_id;

  RETURN jsonb_build_object(
    'id', v_id,
    'estado', v_decision,
    'resuelta_por_id', p_actor_id
  );
END $$;

-- ---------------------------------------------------------------------
-- INSCRIPCION_CONFIRMAR
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sinac.pkg_inscripcion_confirmar(
  p_actor_id bigint,
  p_alumno_id bigint,
  p_periodo_id bigint,
  p_materia_ids integer[]
) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  v_actor public.preregistro_aspirante;
  v_alumno public.preregistro_aspirante;
  v_periodo public.preregistro_periodoinscripcion;
  v_materia_id integer;
  v_creadas integer := 0;
  v_ids bigint[] := ARRAY[]::bigint[];
  v_nueva bigint;
BEGIN
  v_actor := sinac._actor(p_actor_id);
  IF v_actor.rol NOT IN (
    'alumno', 'coordinacion', 'administrador', 'admin', 'servicios', 'servicios_escolares'
  ) AND v_actor.id <> p_alumno_id THEN
    PERFORM sinac._fallar('P0403', 'Sin permiso para confirmar inscripción.', 'ACCESO_DENEGADO');
  END IF;
  IF p_materia_ids IS NULL OR cardinality(p_materia_ids) = 0 THEN
    PERFORM sinac._fallar('P0400', 'materia_ids no puede estar vacío.', 'INSCRIPCION_DATOS_INVALIDOS');
  END IF;

  SELECT * INTO v_alumno FROM public.preregistro_aspirante WHERE id = p_alumno_id AND is_active;
  IF NOT FOUND THEN
    PERFORM sinac._fallar('P0404', 'Alumno no encontrado.', 'ALUMNO_NO_ENCONTRADO');
  END IF;

  SELECT * INTO v_periodo FROM public.preregistro_periodoinscripcion WHERE id = p_periodo_id;
  IF NOT FOUND THEN
    PERFORM sinac._fallar('P0404', 'Periodo de inscripción no encontrado.', 'PERIODO_NO_ENCONTRADO');
  END IF;

  FOREACH v_materia_id IN ARRAY p_materia_ids LOOP
    IF NOT EXISTS (SELECT 1 FROM public.preregistro_materia WHERE id = v_materia_id) THEN
      PERFORM sinac._fallar('P0404', format('Materia %s no encontrada.', v_materia_id), 'MATERIA_NO_ENCONTRADA');
    END IF;
    IF EXISTS (
      SELECT 1 FROM public.preregistro_inscripcion
      WHERE aspirante_id = p_alumno_id
        AND materia_id = v_materia_id
        AND periodo_inscripcion_id = p_periodo_id
    ) THEN
      CONTINUE;
    END IF;
    INSERT INTO public.preregistro_inscripcion (
      aspirante_id, materia_id, periodo_inscripcion_id, estado, validacion_servicios,
      calificacion, parcial_1, parcial_2, parcial_3, horario, extemporanea, motivo_extemporanea,
      registrada_por_id, created_at, updated_at
    ) VALUES (
      p_alumno_id, v_materia_id, p_periodo_id, 'cursando', 'pendiente',
      NULL, NULL, NULL, NULL, '', false, '',
      p_actor_id, now(), now()
    )
    RETURNING id INTO v_nueva;
    v_creadas := v_creadas + 1;
    v_ids := array_append(v_ids, v_nueva);
  END LOOP;

  RETURN jsonb_build_object(
    'alumno_id', p_alumno_id,
    'periodo_id', p_periodo_id,
    'creadas', v_creadas,
    'inscripcion_ids', to_jsonb(v_ids)
  );
END $$;
