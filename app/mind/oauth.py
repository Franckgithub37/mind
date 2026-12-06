"""Serveur d'autorisation OAuth 2.1 minimal et persistant pour le connecteur MIND.

- Enregistrement dynamique des clients (exige par Claude et ChatGPT), limite aux adresses de retour autorisees.
- Ecran de connexion protege par un mot de passe unique (hash scrypt), avec limitation des tentatives.
- Jetons stockes uniquement sous forme de hash SHA-256 en SQLite ; rotation du jeton de renouvellement.
- Jeton de service facultatif (hash SHA-256 en variable d'environnement) pour des scripts ou d'autres agents.
"""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from mcp.server.auth.provider import (
    AccessToken, AuthorizationCode, AuthorizationParams, OAuthAuthorizationServerProvider,
    RefreshToken, RegistrationError, TokenError, construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from . import config

SCOPE = "mind"


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(pw: str, n: int = 2**15, r: int = 8, p: int = 1) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=n, r=r, p=p, maxmem=128 * 1024 * 1024, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${dk.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                             maxmem=128 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(got.hex(), dk)
    except Exception:
        return False


class _RateLimit:
    def __init__(self, limit: int, window: int):
        self.limit, self.window, self.hits = limit, window, defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


LOGIN_LIMIT = _RateLimit(5, 900)        # 5 essais par adresse et par quart d'heure
LOGIN_LIMIT_GLOBAL = _RateLimit(40, 900)  # 40 essais au total par quart d'heure


class Provider(OAuthAuthorizationServerProvider):
    def __init__(self, db_path: str):
        self.db = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS clients(id TEXT PRIMARY KEY, info TEXT, created REAL);
            CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY, client_id TEXT, params TEXT, expires REAL);
            CREATE TABLE IF NOT EXISTS codes(h TEXT PRIMARY KEY, data TEXT, expires REAL);
            CREATE TABLE IF NOT EXISTS access(h TEXT PRIMARY KEY, client_id TEXT, scopes TEXT, expires INTEGER, resource TEXT);
            CREATE TABLE IF NOT EXISTS refresh(h TEXT PRIMARY KEY, client_id TEXT, scopes TEXT, expires INTEGER, resource TEXT);
            CREATE TABLE IF NOT EXISTS audit(ts REAL, event TEXT, detail TEXT);
            """)

    def _q(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def audit(self, event: str, detail: str = ""):
        self._q("INSERT INTO audit VALUES(?,?,?)", (time.time(), event, detail[:500]))

    def connexions(self) -> dict:
        """Resume pour mind_etat : applications connectees et derniers evenements de connexion."""
        now = time.time()
        clients = self._q("SELECT DISTINCT c.info FROM clients c JOIN refresh r ON r.client_id=c.id WHERE r.expires>?", (now,))
        noms = sorted({(json.loads(i[0]).get("client_name") or "application sans nom") for i in clients})
        echecs = self._q("SELECT COUNT(*) FROM audit WHERE event IN('login_failed','login_ratelimited') AND ts>?", (now - 86400,))[0][0]
        return {"applications_connectees": noms, "echecs_de_connexion_24h": echecs}

    # --- clients
    async def get_client(self, client_id: str):
        r = self._q("SELECT info FROM clients WHERE id=?", (client_id,))
        return OAuthClientInformationFull.model_validate_json(r[0][0]) if r else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        for uri in client_info.redirect_uris or []:
            if not any(str(uri).startswith(p) for p in config.ALLOWED_REDIRECT_PREFIXES):
                raise RegistrationError(error="invalid_redirect_uri", error_description=f"URI non autorisee : {uri}")
        self._q("INSERT OR REPLACE INTO clients VALUES(?,?,?)",
                (client_info.client_id, client_info.model_dump_json(), time.time()))
        self.audit("register_client", f"{client_info.client_id} {client_info.client_name or ''}")

    # --- autorisation : on renvoie vers notre ecran de connexion
    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        rid = secrets.token_urlsafe(24)
        self._q("INSERT INTO pending VALUES(?,?,?,?)",
                (rid, client.client_id, params.model_dump_json(), time.time() + 600))
        return f"{config.PUBLIC_URL}/login?req={rid}"

    def complete_login(self, rid: str) -> str | None:
        r = self._q("SELECT client_id, params, expires FROM pending WHERE id=?", (rid,))
        if not r or r[0][2] < time.time():
            return None
        self._q("DELETE FROM pending WHERE id=?", (rid,))
        client_id, params = r[0][0], AuthorizationParams.model_validate_json(r[0][1])
        code = secrets.token_urlsafe(32)
        ac = AuthorizationCode(code=code, scopes=params.scopes or [SCOPE], expires_at=time.time() + 300,
                               client_id=client_id, code_challenge=params.code_challenge,
                               redirect_uri=params.redirect_uri,
                               redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
                               resource=params.resource, subject="proprietaire")
        self._q("INSERT INTO codes VALUES(?,?,?)", (_h(code), ac.model_dump_json(), ac.expires_at))
        self.audit("login_ok", client_id)
        return construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state)

    def pending_exists(self, rid: str) -> bool:
        r = self._q("SELECT expires FROM pending WHERE id=?", (rid,))
        return bool(r) and r[0][0] > time.time()

    async def load_authorization_code(self, client, authorization_code: str):
        r = self._q("SELECT data, expires FROM codes WHERE h=?", (_h(authorization_code),))
        if not r or r[0][1] < time.time():
            return None
        ac = AuthorizationCode.model_validate_json(r[0][0])
        return ac if ac.client_id == client.client_id else None

    def _issue(self, client_id: str, scopes: list[str], resource: str | None) -> OAuthToken:
        at, rt = secrets.token_urlsafe(40), secrets.token_urlsafe(48)
        now = int(time.time())
        self._q("INSERT INTO access VALUES(?,?,?,?,?)", (_h(at), client_id, " ".join(scopes), now + config.ACCESS_TTL, resource))
        self._q("INSERT INTO refresh VALUES(?,?,?,?,?)", (_h(rt), client_id, " ".join(scopes), now + config.REFRESH_TTL, resource))
        return OAuthToken(access_token=at, expires_in=config.ACCESS_TTL, scope=" ".join(scopes), refresh_token=rt)

    async def exchange_authorization_code(self, client, authorization_code: AuthorizationCode) -> OAuthToken:
        n = self._q("SELECT 1 FROM codes WHERE h=?", (_h(authorization_code.code),))
        if not n:
            raise TokenError(error="invalid_grant", error_description="code deja utilise")
        self._q("DELETE FROM codes WHERE h=?", (_h(authorization_code.code),))
        self.audit("token_issued", client.client_id)
        return self._issue(client.client_id, authorization_code.scopes, authorization_code.resource)

    async def load_refresh_token(self, client, refresh_token: str):
        r = self._q("SELECT client_id, scopes, expires, resource FROM refresh WHERE h=?", (_h(refresh_token),))
        if not r or r[0][0] != client.client_id or r[0][2] < time.time():
            return None
        return RefreshToken(token=refresh_token, client_id=r[0][0], scopes=r[0][1].split(), expires_at=r[0][2], resource=r[0][3])

    async def exchange_refresh_token(self, client, refresh_token: RefreshToken, scopes: list[str]) -> OAuthToken:
        self._q("DELETE FROM refresh WHERE h=?", (_h(refresh_token.token),))  # rotation
        return self._issue(client.client_id, scopes or refresh_token.scopes, refresh_token.resource)

    async def load_access_token(self, token: str):
        if config.SERVICE_TOKEN_SHA256 and hmac.compare_digest(_h(token), config.SERVICE_TOKEN_SHA256):
            return AccessToken(token=token, client_id="service", scopes=[SCOPE], expires_at=None, subject="service")
        r = self._q("SELECT client_id, scopes, expires, resource FROM access WHERE h=?", (_h(token),))
        if not r or r[0][2] < time.time():
            return None
        return AccessToken(token=token, client_id=r[0][0], scopes=r[0][1].split(), expires_at=r[0][2], resource=r[0][3])

    async def revoke_token(self, token) -> None:
        self._q("DELETE FROM access WHERE h=?", (_h(token.token),))
        self._q("DELETE FROM refresh WHERE h=?", (_h(token.token),))

    def purge(self):
        now = time.time()
        for table in ("pending", "codes", "access", "refresh"):
            self._q(f"DELETE FROM {table} WHERE expires<?", (now,))
        self._q("DELETE FROM audit WHERE ts<?", (now - 180 * 86400,))
        # applications enregistrees il y a plus de 6 mois et sans session en cours
        self._q("DELETE FROM clients WHERE created<? AND id NOT IN (SELECT client_id FROM refresh UNION SELECT client_id FROM access)",
                (now - 180 * 86400,))


CSS = """body{font-family:system-ui,sans-serif;background:#0f1b2d;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}
.b{background:#fff;padding:32px;border-radius:14px;box-shadow:0 8px 30px #0005;width:340px;max-width:88vw;font-size:14px;line-height:1.5;color:#223}
h1{font-size:22px;margin:0 0 4px;letter-spacing:3px;color:#0f1b2d} p{color:#556;margin:0 0 16px}
input{width:100%;box-sizing:border-box;padding:11px;border:1px solid #c5ccd6;border-radius:8px;margin-bottom:14px;font-size:15px}
button{width:100%;padding:11px;border:0;border-radius:8px;background:#e8730c;color:#fff;font-size:15px;font-weight:600;cursor:pointer}
code{background:#eef2f7;padding:2px 6px;border-radius:4px;word-break:break-all} .err{color:#b00020;margin-bottom:12px}"""

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MIND - Connexion</title><style>{css}</style></head><body>
<form class="b" method="post" action="/login"><h1>MIND</h1><p>Autoriser cette application a lire et ecrire dans votre second cerveau.</p>
{err}<input type="hidden" name="req" value="{req}"><input type="password" name="password" placeholder="Mot de passe MIND" autofocus required>
<button type="submit">Autoriser</button></form></body></html>"""

INFO_PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MIND</title><style>{css}</style></head><body><div class="b" style="width:480px"><h1>MIND</h1>
<p><b>Votre second cerveau est en service.</b></p>
<p>Adresse du connecteur a ajouter dans Claude ou ChatGPT :<br><code>{url}/mcp</code></p>
<p>Cette page ne demande rien : la connexion se fait depuis votre assistant (connecteur personnalise), qui ouvrira
l'ecran de mot de passe. Le mot de passe est dans le fichier <code>/root/MIND-ACCES.txt</code> de votre serveur.</p>
</div></body></html>"""


def register_routes(mcp_server, provider: Provider):
    origins = sorted({f"{u.scheme}://{u.netloc}" for u in map(urlparse, config.ALLOWED_REDIRECT_PREFIXES) if u.netloc})
    sec_headers = {"X-Frame-Options": "DENY", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                   "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self' "
                   + " ".join(o + (":*" if o.startswith("http://") else "") for o in origins)}

    def info(status: int = 200) -> Response:
        return HTMLResponse(INFO_PAGE.format(css=CSS, url=html.escape(config.PUBLIC_URL)), status_code=status, headers=sec_headers)

    @mcp_server.custom_route("/", methods=["GET"])
    async def home(request: Request) -> Response:
        return info()

    @mcp_server.custom_route("/login", methods=["GET", "POST"])
    async def login(request: Request) -> Response:
        if request.method == "GET":
            rid = request.query_params.get("req", "")
            if not provider.pending_exists(rid):
                return info(400)
            return HTMLResponse(PAGE.format(css=CSS, err="", req=html.escape(rid)), headers=sec_headers)
        form = await request.form()
        rid, pw = str(form.get("req", "")), str(form.get("password", ""))
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[-1].strip()
        if not LOGIN_LIMIT.allow(ip) or not LOGIN_LIMIT_GLOBAL.allow("tous"):
            provider.audit("login_ratelimited", ip)
            return HTMLResponse("Trop de tentatives, reessayez dans 15 minutes.", status_code=429, headers=sec_headers)
        if not config.LOGIN_PASSWORD_HASH or not check_password(pw.strip(), config.LOGIN_PASSWORD_HASH):
            provider.audit("login_failed", ip)
            return HTMLResponse(PAGE.format(css=CSS, err='<div class="err">Mot de passe incorrect.</div>', req=html.escape(rid)),
                                status_code=401, headers=sec_headers)
        url = provider.complete_login(rid)
        if not url:
            return HTMLResponse("Demande expiree, relancez la connexion depuis votre assistant.", status_code=400, headers=sec_headers)
        return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})

    @mcp_server.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> Response:
        return Response(json.dumps({"status": "ok", "service": "mind", "version": config.VERSION}), media_type="application/json")
