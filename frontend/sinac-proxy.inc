# Resolver Docker embebido: evita cachear una IP externa si `backend`
# no existe aún al arrancar nginx (síntoma: 404 de otro servicio en :8000).
resolver 127.0.0.11 valid=10s ipv6=off;
set $sinac_backend_host backend;
proxy_pass http://$sinac_backend_host:8000;
proxy_http_version 1.1;
proxy_set_header Host $http_host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $sinac_proto;
proxy_set_header X-Request-ID $sinac_req_id;
proxy_set_header Connection $sinac_connection_upgrade;
proxy_hide_header X-Powered-By;
proxy_hide_header Server;
proxy_hide_header X-Request-ID;
add_header X-Request-ID $sinac_req_id always;
proxy_read_timeout 120s;
proxy_send_timeout 120s;
