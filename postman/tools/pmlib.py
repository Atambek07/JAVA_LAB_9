"""Общие помощники генераторов Postman-коллекций (формат v2.1). Копия лежит в каждой лабе ЛР 8–10."""
import json, struct, subprocess, zlib
from pathlib import Path

SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"


def png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))


def script(kind, *lines):
    return {"listen": kind, "script": {"exec": list(lines), "type": "text/javascript"}}


def save(var, expr):
    return f"if (pm.response.code < 300) pm.collectionVariables.set('{var}', {expr});"


def codes(*c):
    return f"pm.test('статус {'/'.join(map(str, c))}', () => pm.expect(pm.response.code).to.be.oneOf({list(c)}));"


def has(*parts):
    """Тест: HTML/текст ответа содержит каждую строку."""
    return [f"pm.test('есть «{p}»', () => pm.expect(pm.response.text()).to.include({json.dumps(p, ensure_ascii=False)}));" for p in parts]


def hasnt(*parts):
    return [f"pm.test('нет «{p}»', () => pm.expect(pm.response.text()).to.not.include({json.dumps(p, ensure_ascii=False)}));" for p in parts]


def location(part):
    return f"pm.test('редирект на {part}', () => pm.expect(pm.response.headers.get('Location') || '').to.include('{part}'));"


wait = lambda ms: f"setTimeout(() => {{}}, {ms});"
bearer = lambda var: {"type": "bearer", "bearer": [{"key": "token", "value": "{{" + var + "}}", "type": "string"}]}


def req(name, method, path, desc, token=None, body=None, form=None, file=None, headers=(),
        tests=(), pre=(), anon=False, no_redirect=False, no_cookies=False):
    """path — путь от {{baseUrl}} или полный адрес с другой переменной ({{dockerUrl}}/...); token — своя переменная токена; anon — noauth; иначе наследуется Bearer {{adminToken}} коллекции."""
    r = {"method": method, "header": [{"key": k, "value": v} for k, v in headers],
         "url": path if path.startswith("{{") else "{{baseUrl}}" + path, "description": desc}
    if not path.startswith(("{{", "/api", "/actuator", "/v3", "/js", "/css")):
        # как браузер: иначе Spring отдаёт ошибки 403/404 в JSON, а не страницами error/*.html
        r["header"].append({"key": "Accept", "value": "text/html"})
    if token:
        r["auth"] = bearer(token)
    elif anon:
        r["auth"] = {"type": "noauth"}
    if body is not None:
        r["header"].append({"key": "Content-Type", "value": "application/json"})
        r["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2),
                     "options": {"raw": {"language": "json"}}}
    if form is not None:
        r["body"] = {"mode": "urlencoded", "urlencoded": [{"key": k, "value": v} for k, v in form.items()]}
    if file:
        r["body"] = {"mode": "formdata", "formdata": [{"key": "file", "type": "file", "src": file}]}
    ev = [script("test", *tests)]
    if pre:
        ev.insert(0, script("prerequest", *pre))
    item = {"name": name, "request": r, "event": ev}
    ppb = {}
    if no_redirect:
        ppb["followRedirects"] = False
    if no_cookies:
        ppb["disableCookies"] = True
    if ppb:
        item["protocolProfileBehavior"] = ppb
    return item


def folder(name, desc, *items):
    return {"name": name, "description": desc, "item": list(items)}


RUN_ID = script("prerequest",
                "if (!pm.collectionVariables.get('runId') || pm.info.requestName.startsWith('00')) {",
                "  pm.collectionVariables.set('runId', String(Date.now() % 100000).padStart(5, '0'));",
                "}")


def collection(name, desc, variables, items, extra_events=()):
    return {"info": {"name": name, "schema": SCHEMA, "description": desc},
            "auth": bearer("adminToken"),
            "event": [RUN_ID, *extra_events],
            "variable": [{"key": k, "value": ""} for k in ["runId", "adminToken", *variables]],
            "item": items}


def write(out, filename, col):
    out.mkdir(parents=True, exist_ok=True)
    (out / filename).write_text(json.dumps(col, ensure_ascii=False, indent=2))
    n = lambda items: sum(n(i["item"]) if "item" in i else 1 for i in items)
    print("ok:", out / filename, n(col["item"]), "requests in", len(col["item"]), "folders")


def env_file(out, name, base_url, username, password, **extra):
    """Окружение Postman с паролем админа — файл в .gitignore, значения в консоль не печатаются."""
    env = {"name": name, "values": [
        {"key": "baseUrl", "value": base_url, "enabled": True},
        {"key": "adminUsername", "value": username, "enabled": True},
        {"key": "adminPassword", "value": password, "type": "secret", "enabled": True},
        *({"key": k, "value": v, "enabled": True} for k, v in extra.items())]}
    path = out / (name.replace(" ", "-") + ".postman_environment.json")
    path.write_text(json.dumps(env, ensure_ascii=False, indent=2))
    print("env:", path)


def dotenv(path):
    vals = {}
    for line in Path(path).read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def container_env(container):
    out = subprocess.run(["docker", "inspect", container, "--format", "{{json .Config.Env}}"],
                         capture_output=True, text=True, check=True).stdout
    return dict(e.split("=", 1) for e in json.loads(out))
