# SINAC NEXT

Sistema de información académica para el posgrado del Cinvestav: preregistro y admisión,
inscripciones y cargas académicas, tesis y defensa, expediente digital, egreso y credencial.

## Arquitectura

| Servicio | Tecnología | Dirección local |
|---|---|---|
| frontend | React 18 (Vite) servido por nginx | http://localhost:3000 |
| backend | Django 5.2 + Django REST Framework (JWT) | http://localhost:8000/health/ |
| camunda | Camunda 7.24 (procesos BPMN de `camunda/`) | http://localhost:8081 |
| postgres | PostgreSQL 15 | localhost:5433 |
| alertas | `generar_alertas_automatizadas` cada hora | — |
| respaldos | `pg_dump` y archivos de `media`, cada 24 h en `./respaldos` | — |

Todos los puertos se publican solo en `127.0.0.1`.

## Puesta en marcha

1. Copia `.env.example` como `.env` y define al menos `POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`
   (50 caracteres o más) y `CAMUNDA_PASSWORD`. No subas `.env` al repositorio.
2. Levanta los servicios:

   ```powershell
   docker compose up --build -d
   docker compose exec backend python manage.py configurar_camunda
   docker compose exec backend python manage.py crear_admin_sinac
   ```

3. Solo para demostración: `docker compose exec backend python manage.py cargar_datos_prueba`
   crea cuentas por rol con contraseñas conocidas. No lo ejecutes en producción.

Con `DJANGO_DEBUG=false` el backend corre con gunicorn y exige la clave secreta; con `true`
usa `runserver` y acepta cualquier host. Para producción revisa también `DJANGO_HTTPS`,
`DJANGO_ALLOWED_HOSTS`, `SINAC_URL_PUBLICA` y las variables `EMAIL_*` (sin SMTP no se envían correos).

## Pruebas

```powershell
docker compose exec backend python manage.py test preregistro   # backend (PostgreSQL)
cd frontend; npm ci; npm run lint; npm test                       # frontend (ESLint + Vitest/axe)
python tests/smoke_test.py                                        # servicios arriba
```

## Respaldos y restauración

El servicio `respaldos` deja en `./respaldos` un `sinac_AAAAMMDD_HHMM.dump` y un
`..._media.tar.gz` diarios y conserva `RESPALDOS_DIAS` días (14 por omisión). Para restaurar:

```powershell
docker compose stop backend alertas
docker compose exec -T postgres pg_restore -U camunda -d camunda --clean --if-exists < respaldos\sinac_AAAAMMDD_HHMM.dump
docker compose run --rm -v ${PWD}\respaldos:/r --entrypoint sh backend -c "tar -xzf /r/sinac_AAAAMMDD_HHMM_media.tar.gz -C /app/media"
docker compose start backend alertas
```

Prueba la restauración periódicamente en un entorno aparte; un respaldo que no se ha restaurado
no está comprobado.

## Documentación

Los manuales técnico y de usuario, los diagramas y el informe de auditoría están en `docs/`.
