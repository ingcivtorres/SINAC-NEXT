"""Prueba viva Fase B (Envoy) — evidencia local."""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("PETICIONES_TOKEN_SERVICIO") or os.environ.get("SERVICIO_DATOS_TOKEN") or ""
ENVOY = "http://127.0.0.1:8091"
API = "http://127.0.0.1:8000"


def post_json(url, payload, headers=None, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}, dict(resp.headers)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return e.code, parsed, dict(e.headers)


def patch_json(url, payload, headers=None, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="PATCH",
        headers={"Content-Type": "application/json", "Accept": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return e.code, parsed


def main():
    resultados = []

    st, body, hdrs = post_json(
        f"{ENVOY}/api/v1/peticiones",
        {"palabraClave": "DOCUMENTO_REVISAR", "parametros": {
            "actor_id": 2, "documento_id": 1, "estado": "pendiente",
        }},
        headers={"X-Service-Token": TOKEN, "X-Request-Id": "lab-fase-b-1"},
    )
    ok = st == 200 and body.get("exito") is True
    resultados.append(("envoy_peticiones", ok, st, body.get("datos") or body))
    print("1 envoy_peticiones", ok, st, body.get("datos") or body.get("error"))
    print("   x-request-id", hdrs.get("x-request-id") or hdrs.get("X-Request-Id"))

    st, body, _ = post_json(f"{ENVOY}/api/otra", {}, headers={"X-Service-Token": TOKEN})
    err = (body.get("error") or {}) if isinstance(body, dict) else {}
    ok = st == 404 and err.get("category") == "NO_ENCONTRADO"
    resultados.append(("envoy_fallback_api", ok, st, body))
    print("2 envoy_fallback", ok, st, err.get("category"), err.get("code"))

    st, login = post_json(f"{API}/api/auth/login/", {"usuario": "LABCOORD", "password": "Segura2026x"})[:2]
    ok = st == 200 and "access" in login
    resultados.append(("login", ok, st, {}))
    print("3 login", ok, st)
    if not ok:
        return 1

    st, rev = patch_json(
        f"{API}/api/coordinacion/documentos/1/revision/",
        {"revisado": True, "comentario": "via envoy"},
        headers={"Authorization": f"Bearer {login['access']}"},
    )
    ok = st == 200
    resultados.append(("django_via_envoy", ok, st, rev if not ok else {"ok": True}))
    print("4 django_via_envoy", ok, st)

    fallos = [r for r in resultados if not r[1]]
    out = Path(
        os.environ.get(
            "SINAC_RESULTADOS_DIR",
            r"C:\Users\dzgar\Residencias\Resultados-Implementacion\SINAC",
        )
    ) / "evidencia" / "12_faseB_envoy.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(
            f"{'OK' if ok else 'FAIL'} {n} http={st} detalle={json.dumps(d, ensure_ascii=False)[:400]}"
            for n, ok, st, d in resultados
        ) + "\n",
        encoding="utf-8",
    )
    print("---")
    print("PASS" if not fallos else f"FAIL {len(fallos)}")
    print("evidencia", out)
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
