"""Configuration de MIND, lue depuis l'environnement (fichier /opt/mind/.env)."""
import os

VERSION = "1.1.0"


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


PUBLIC_URL = _env("PUBLIC_URL", "http://localhost:8100").rstrip("/")
DATA_DIR = _env("MIND_DATA_DIR", "/data")
AUTH_DB = _env("AUTH_DB", os.path.join(DATA_DIR, "auth", "oauth.sqlite3"))
INDEX_DB = _env("INDEX_DB", os.path.join(DATA_DIR, "index", "index.sqlite3"))

# Recherche par le sens
EMBED_MODEL = _env("EMBED_MODEL", "ibm-granite/granite-embedding-97m-multilingual-r2")
EMBED_REVISION = _env("EMBED_REVISION", "d0638e6c9b1f30388df3fd3187951b547c422883")  # version figee du modele
EMBED_ONNX_FILE = _env("EMBED_ONNX_FILE", "onnx/model.onnx")
EMBED_POOLING = _env("EMBED_POOLING", "cls")  # cls ou mean, selon le modele
EMBED_BATCH = int(_env("EMBED_BATCH", "8"))
EMBED_MAX_TOKENS = int(_env("EMBED_MAX_TOKENS", "512"))
EMBED_THREADS = int(_env("EMBED_THREADS", "2"))
FAKE_MODEL = _env("MIND_FAKE_MODEL", "") == "1"  # tests uniquement
CHUNK_TARGET = int(_env("CHUNK_TARGET", "1400"))  # caracteres
CHUNK_MAX = int(_env("CHUNK_MAX", "2200"))
CHUNK_OVERLAP = int(_env("CHUNK_OVERLAP", "200"))
DENSE_K = int(_env("DENSE_K", "40"))
BM25_K = int(_env("BM25_K", "40"))
INDEX_INTERVAL_MIN = int(_env("INDEX_INTERVAL_MIN", "120"))

# Outils search / fetch attendus par ChatGPT hors mode developpeur (0 pour les masquer)
CHATGPT_COMPAT = _env("CHATGPT_COMPAT", "1") == "1"

# Connexion OAuth
LOGIN_PASSWORD_HASH = _env("LOGIN_PASSWORD_HASH", "")  # scrypt$n$r$p$sel$hash
SERVICE_TOKEN_SHA256 = _env("SERVICE_TOKEN_SHA256", "")  # facultatif : scripts, autres agents
ACCESS_TTL = int(_env("ACCESS_TTL_SECONDS", str(8 * 3600)))
REFRESH_TTL = int(_env("REFRESH_TTL_SECONDS", str(30 * 24 * 3600)))
ALLOWED_REDIRECT_PREFIXES = [p.strip() for p in _env(
    "ALLOWED_REDIRECT_PREFIXES",
    "https://claude.ai/,https://claude.com/,https://chatgpt.com/,https://chat.openai.com/,http://localhost,http://127.0.0.1",
).split(",") if p.strip()]
