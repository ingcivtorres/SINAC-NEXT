"""Prueba viva Fase A/B — evidencia local."""
import json
import os
import subprocess
import sys
from pathlib import Path
import urllib.error
import urllib.request

TOKEN = os.environ.get("PETICIONES_TOKEN_SERVICIO") or os.environ.get("SERVICIO_DATOS_TOKEN") or ""
MICRO = "http://127.0.0.1:5094"
API = "http://127.0.0.1:8000"
ENVOY = "http://127.0.0.1:8091"


def post_json(url, payload, headers=None, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method="POST",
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


def get_json(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={"Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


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

    # 1) Micro directo
    st, body = post_json(
        f"{MICRO}/api/v1/peticiones",
        {"palabraClave": "DOCUMENTO_REVISAR", "parametros": {
            "actor_id": 2, "documento_id": 1, "estado": "pendiente", "comentario": "reset",
        }},
        headers={"X-Service-Token": TOKEN},
    )
    ok = st == 200 and body.get("exito") is True
    resultados.append(("micro_directo_documento", ok, st, body))
    print("1 micro_directo", ok, st, body.get("datos") or body.get("error"))

    # 2) Login + revisión vía Django (bandera 1)
    st, login = post_json(f"{API}/api/auth/login/", {"usuario": "LABCOORD", "password": "Segura2026x"})
    ok = st == 200 and "access" in login
    resultados.append(("login_coord", ok, st, {k: login.get(k) for k in ("access",) if k in login} or login))
    print("2 login", ok, st)
    if not ok:
        return 1
    auth = {"Authorization": f"Bearer {login['access']}"}

    st, rev = patch_json(
        f"{API}/api/coordinacion/documentos/1/revision/",
        {"revisado": True, "comentario": "visto en lab"},
        headers=auth,
    )
    ok = st == 200
    resultados.append(("django_documento_via_micro", ok, st, rev if not ok else {"ok": True}))
    print("3 django_doc", ok, st, (rev.get("error") if isinstance(rev, dict) else rev) if not ok else "OK")

    # 3) Micro caído
    subprocess.run(["docker", "stop", "sinac-servicio-peticiones"], check=False, capture_output=True)
    st, caido = patch_json(
        f"{API}/api/coordinacion/documentos/1/revision/",
        {"revisado": False},
        headers=auth,
        timeout=8,
    )
    cat = None
    if isinstance(caido, dict):
        err = caido.get("error") or {}
        cat = err.get("category") if isinstance(err, dict) else None
    ok = st in (502, 503, 504) and (cat == "NO_DISPONIBLE" or st == 503)
    resultados.append(("micro_caido_escritura", ok, st, caido))
    print("4 micro_caido", ok, st, cat or caido)

    st, login2 = post_json(f"{API}/api/auth/login/", {"usuario": "LABCOORD", "password": "Segura2026x"})
    ok = st == 200 and "access" in login2
    resultados.append(("login_con_micro_caido", ok, st, {}))
    print("5 login_caido", ok, st)

    subprocess.run(["docker", "start", "sinac-servicio-peticiones"], check=False, capture_output=True)
    # espera ready
    import time
    for _ in range(30):
        try:
            st, ready = get_json(f"{MICRO}/health/ready")
            if st == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    print("6 micro_restarted", st)

    # resumen
    fallos = [r for r in resultados if not r[1]]
    print("---")
    print("PASS" if not fallos else f"FAIL {len(fallos)}")
    out = Path(
        os.environ.get(
            "SINAC_RESULTADOS_DIR",
            r"C:\Users\dzgar\Residencias\Resultados-Implementacion\SINAC",
        )
    ) / "evidencia" / "11_faseA_vivo.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for nombre, ok, st, detalle in resultados:
        lines.append(f"{'OK' if ok else 'FAIL'} {nombre} http={st} detalle={json.dumps(detalle, ensure_ascii=False)[:500]}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("evidencia", out)
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
