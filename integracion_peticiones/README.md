# Integración microser_peticiones (lab SINAC)

SQL `sinac.pkg_*`, catálogo `paquetes.sinac.json` y `envoy.sinac.yaml` para Fase A/B.

## Aplicar SQL (una vez)

```powershell
docker cp integracion_peticiones/sql/01_paquetes_sinac.sql camunda-postgres:/tmp/
docker cp integracion_peticiones/sql/03_permisos_sinac.sql camunda-postgres:/tmp/
docker exec camunda-postgres psql -U camunda -d camunda -f /tmp/01_paquetes_sinac.sql
docker exec camunda-postgres psql -U camunda -d camunda -f /tmp/03_permisos_sinac.sql
docker exec camunda-postgres psql -U camunda -d camunda -c "ALTER ROLE app_peticiones PASSWORD '…';"
```

## Levantar micro (+ Envoy)

En `.env` (no versionar): `PETICIONES_TOKEN_SERVICIO`, `PETICIONES_DB_PASSWORD`, y para lab:

```
SINAC_USAR_SERVICIO_DATOS=1
SERVICIO_DATOS_URL=http://servicio_peticiones_sinac:8080
SERVICIO_DATOS_TOKEN=<mismo token>
```

Fase B: `SERVICIO_DATOS_URL=http://envoy_sinac:10000`.

```powershell
docker compose -f docker-compose.yml -f docker-compose.sinac.yml up -d servicio_peticiones_sinac
docker compose -f docker-compose.yml -f docker-compose.sinac.yml up -d --force-recreate backend
# Fase B
docker compose -f docker-compose.yml -f docker-compose.sinac.yml up -d envoy_sinac
```

Puertos lab: micro `127.0.0.1:5094`, Envoy `127.0.0.1:8091`.

**Nota:** este SQL/catálogo es de laboratorio hasta que el equipo de microservicios entregue el oficial; las `palabraClave` deben conservarse.
