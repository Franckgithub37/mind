"""Recherche par le sens dans le coffre : modele Granite + mots exacts (BM25), sans service externe.

- Les notes sont decoupees par titres, chaque extrait est transforme en vecteur par le modele
  (ibm-granite/granite-embedding-97m-multilingual-r2 par defaut, Apache 2.0, execute sur la VM avec ONNX Runtime).
- L'index vit dans un fichier SQLite ; il se reconstruit a tout moment depuis le coffre.
- Mise a jour incrementale : seules les notes nouvelles ou modifiees sont recalculees.
- Recherche hybride : proximite de sens + BM25, fusionnees (RRF). Si le modele n'est pas disponible,
  la recherche fonctionne en mots exacts seulement (mode degrade, signale dans mind_etat).
_Corbeille/, 90_Modeles/ (gabarits) et les dossiers caches ne sont jamais indexes.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata

import numpy as np

from . import config, vault
from .decoupe import _clean, _front_matter, _pack, _sections

EXCLUS = {"_Corbeille", "90_Modeles"}
INDEX_EXT = {".md", ".txt", ".csv"}
MAX_FILE = 2_000_000

_lock = threading.RLock()
_run_lock = threading.Lock()
_model_lock = threading.Lock()
_db = None
_model = None
_model_state = "non charge"
_model_essai = 0.0
_mem = {"ids": [], "docs": [], "metas": [], "mat": None, "rangs": None, "bm25": None, "count": -1}
_last_run: dict = {}


# ------------------------------------------------------------------ modele
def _fake_vec(t: str) -> list[float]:
    v = np.zeros(64, dtype="float32")
    for w in tokenize(t):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
    n = float(np.linalg.norm(v)) or 1.0
    return (v / n).tolist()


def model():
    """Modele charge, ou None s'il ne l'est pas (encore) : ne bloque jamais. Voir charger_modele()."""
    global _model_state
    if config.FAKE_MODEL:
        _model_state = "test"
        return "fake"
    return _model


def charger_modele(force: bool = False) -> bool:
    """Telecharge (au premier demarrage) puis charge le modele avec ONNX Runtime, sans PyTorch. Bloquant : a appeler
    depuis une tache de fond. En cas d'echec (reseau, memoire), nouvel essai au plus toutes les 10 minutes."""
    global _model, _model_state, _model_essai
    if config.FAKE_MODEL or _model is not None:
        return True
    with _model_lock:
        if _model is not None:
            return True
        if not force and time.time() - _model_essai < 600:
            return False
        _model_essai = time.time()
        _model_state = "chargement"
        try:
            import onnxruntime as ort
            from huggingface_hub import hf_hub_download
            from tokenizers import Tokenizer
            rev = config.EMBED_REVISION or None
            tok = Tokenizer.from_file(hf_hub_download(config.EMBED_MODEL, "tokenizer.json", revision=rev))
            tok.enable_truncation(max_length=config.EMBED_MAX_TOKENS)
            if tok.padding is None:
                tok.enable_padding()
            so = ort.SessionOptions()
            so.intra_op_num_threads = config.EMBED_THREADS
            so.inter_op_num_threads = 1
            sess = ort.InferenceSession(hf_hub_download(config.EMBED_MODEL, config.EMBED_ONNX_FILE, revision=rev),
                                        so, providers=["CPUExecutionProvider"])
            _model, _model_state = (tok, sess, {i.name for i in sess.get_inputs()}), "pret"
        except Exception as e:  # pas de reseau au premier demarrage, memoire insuffisante...
            _model_state = "indisponible : " + " ".join(str(e).split())[:160]
    return _model is not None


def embed(texts: list[str], query: bool = False):
    """Vecteurs normalises (cosinus = produit scalaire). Granite n'utilise pas de prefixe requete/document."""
    m = model()
    if m is None:
        return None
    if m == "fake":
        return np.array([_fake_vec(t) for t in texts], dtype="float32")
    tok, sess, names = m
    ordre = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # lots de longueurs voisines : moins de calcul perdu
    out = []
    for i in range(0, len(ordre), config.EMBED_BATCH):
        encs = tok.encode_batch([texts[j] for j in ordre[i:i + config.EMBED_BATCH]])
        ids = np.array([e.ids for e in encs], dtype=np.int64)
        att = np.array([e.attention_mask for e in encs], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": att}
        if "token_type_ids" in names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        o = sess.run(None, feeds)[0]
        if o.ndim == 3:  # sortie par jeton : on applique le regroupement du modele
            if config.EMBED_POOLING == "mean":
                w = att[:, :, None].astype("float32")
                o = (o * w).sum(1) / np.maximum(w.sum(1), 1e-9)
            else:  # cls
                o = o[:, 0, :]
        out.append(o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-12))
    res = np.empty((len(texts), out[0].shape[1]), dtype="float32")
    res[ordre] = np.vstack(out)
    return res


# ------------------------------------------------------------------ stockage
def db():
    global _db
    with _lock:
        if _db is None:
            os.makedirs(os.path.dirname(config.INDEX_DB), exist_ok=True)
            _db = sqlite3.connect(config.INDEX_DB, check_same_thread=False, isolation_level=None)
            _db.execute("PRAGMA journal_mode=WAL")
            _db.executescript("""
            CREATE TABLE IF NOT EXISTS fichiers(chemin TEXT PRIMARY KEY, sha TEXT, taille INTEGER, mtime INTEGER);
            CREATE TABLE IF NOT EXISTS extraits(id INTEGER PRIMARY KEY, chemin TEXT, texte TEXT, meta TEXT, vec BLOB);
            CREATE INDEX IF NOT EXISTS extraits_chemin ON extraits(chemin);
            CREATE TABLE IF NOT EXISTS info(k TEXT PRIMARY KEY, v TEXT);
            """)
        return _db


def _q(sql, args=()):
    with _lock:
        return db().execute(sql, args).fetchall()


STOP = set("""a au aux avec ce ces dans de des du elle en et eux il ils je la le les leur lui ma mais me meme mes moi mon ne
nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y
est sont ete etre avoir ont the of and to in for is on with by as at or be this that from an are it its""".split())


def tokenize(text: str) -> list[str]:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    out = []
    for tok in re.findall(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", t):
        if tok in STOP or len(tok) < 2:
            continue
        out.append(tok)
        if any(c in tok for c in "._-"):
            out.extend(p for p in re.split(r"[._-]", tok) if len(p) > 1 and p not in STOP)
    return out


def _load(force: bool = False):
    """Charge l'index en memoire (textes, metadonnees, matrice des vecteurs, BM25)."""
    from rank_bm25 import BM25Okapi
    with _lock:
        n = _q("SELECT COUNT(*) FROM extraits")[0][0]
        if not force and n == _mem["count"]:
            return
        rows = _q("SELECT id, texte, meta, vec FROM extraits ORDER BY id")
        _mem["ids"] = [r[0] for r in rows]
        _mem["docs"] = [r[1] for r in rows]
        _mem["metas"] = [json.loads(r[2]) for r in rows]
        avec = [i for i, r in enumerate(rows) if r[3]]
        vecs = [np.frombuffer(rows[i][3], dtype="float32") for i in avec]
        ok = bool(vecs) and len({v.shape for v in vecs}) == 1
        _mem["mat"] = np.vstack(vecs) if ok else None  # lignes = extraits qui ont un vecteur
        _mem["rangs"] = np.array(avec, dtype=np.int64) if ok else None
        _mem["bm25"] = BM25Okapi([tokenize(d) for d in _mem["docs"]]) if rows else None
        _mem["count"] = n


# ------------------------------------------------------------------ lecture des notes
def _univers(rel: str) -> str:
    top = rel.split("/", 1)[0] if "/" in rel else ""
    return re.sub(r"^\d+_", "", top).lower() or "racine"


def iter_files():
    for cur, dirs, files in os.walk(vault.ROOT):
        rel_cur = vault._rel(cur)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (rel_cur == "." and d in EXCLUS))
        for f in sorted(files):
            if f.startswith(".") or ".tmp-ecriture" in f or os.path.splitext(f)[1].lower() not in INDEX_EXT:
                continue
            p = os.path.join(cur, f)
            try:
                if os.path.getsize(p) <= MAX_FILE:
                    yield p
            except OSError:
                continue


def chunk_file(path: str) -> tuple[str, list[str], list[dict]]:
    raw = open(path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8", errors="replace")
    rel = vault._rel(path)
    meta, body = _front_matter(text)
    titre = os.path.splitext(os.path.basename(rel))[0]
    h1 = re.search(r"^#\s+(.+)$", body, re.M)
    if h1:
        titre = h1.group(1).strip()[:200]
    base = {"chemin": rel, "titre": titre, "univers": _univers(rel), "type": _clean(meta.get("type")).lower(),
            "projet": _clean(meta.get("projet")), "statut": _clean(meta.get("statut")).lower(),
            "modifie": dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")}
    docs, metas = [], []
    sections = _sections(body) or [("", body.strip())]
    for section, stext in sections:
        for piece in _pack(stext):
            if len(piece.strip()) < 20 and len(sections) > 1:
                continue
            head = f"[Note : {titre} | Chemin : {rel}" + (f" | Section : {section}" if section else "") + "]"
            docs.append(head + "\n" + piece)
            metas.append({**base, "section": section[:300]})
    if not docs:
        docs.append(f"[Note : {titre} | Chemin : {rel}]\n{body.strip()[:500]}")
        metas.append({**base, "section": ""})
    return sha, docs, metas


# ------------------------------------------------------------------ indexation
def reindex(full: bool = False) -> dict:
    """Met l'index en phase avec le coffre. full=True reconstruit tout."""
    if not _run_lock.acquire(blocking=False):
        return {"statut": "deja en cours", "dernier_passage": dict(_last_run)}
    try:
        t0 = time.time()
        has_model = model() is not None
        signature = f"{config.EMBED_MODEL}@{config.EMBED_REVISION}/{config.EMBED_ONNX_FILE}" + ("|test" if config.FAKE_MODEL else "")
        prev = _q("SELECT v FROM info WHERE k='modele'")
        prev = prev[0][0] if prev else None
        if full or (has_model and prev not in (None, signature, "sans-modele")):  # changement de modele : tout recalculer
            _q("DELETE FROM extraits")
            _q("DELETE FROM fichiers")
        if has_model or prev is None:
            _q("INSERT OR REPLACE INTO info VALUES('modele', ?)", (signature if has_model else "sans-modele",))
        # notes indexees pendant que le modele n'etait pas disponible : leurs vecteurs sont a calculer
        en_attente = {r[0] for r in _q("SELECT DISTINCT chemin FROM extraits WHERE vec IS NULL")} if has_model else set()
        state = {r[0]: r[1:] for r in _q("SELECT chemin, sha, taille, mtime FROM fichiers")}
        seen, added, updated, chunks, errors = set(), 0, 0, 0, 0
        for p in iter_files():
            rel = vault._rel(p)
            seen.add(rel)
            old = state.get(rel)
            try:
                st = os.stat(p)
                if old and old[1] == st.st_size and old[2] == int(st.st_mtime) and rel not in en_attente:
                    continue  # inchange : rien a relire
                sha, docs, metas = chunk_file(p)
                if old and old[0] == sha and rel not in en_attente:
                    _q("UPDATE fichiers SET taille=?, mtime=? WHERE chemin=?", (st.st_size, int(st.st_mtime), rel))
                    continue  # date changee, contenu identique
                vecs = embed(docs) if has_model else None
            except Exception as e:  # une note illisible ne bloque pas les autres
                errors += 1
                vault._audit("index_erreur", chemin=rel, erreur=str(e)[:200])
                continue
            with _lock:
                db().execute("BEGIN")
                db().execute("DELETE FROM extraits WHERE chemin=?", (rel,))
                db().executemany("INSERT INTO extraits(chemin, texte, meta, vec) VALUES(?,?,?,?)",
                                 [(rel, d, json.dumps(m, ensure_ascii=False), vecs[i].tobytes() if vecs is not None else None)
                                  for i, (d, m) in enumerate(zip(docs, metas))])
                db().execute("INSERT OR REPLACE INTO fichiers VALUES(?,?,?,?)", (rel, sha, st.st_size, int(st.st_mtime)))
                db().execute("COMMIT")
            chunks += len(docs)
            updated += bool(old)
            added += not old
        removed = [r for r in state if r not in seen]
        for r in removed:
            _q("DELETE FROM extraits WHERE chemin=?", (r,))
            _q("DELETE FROM fichiers WHERE chemin=?", (r,))
        _load(force=bool(added or updated or removed or full))
        res = {"statut": "ok", "notes_indexees": len(seen), "ajoutees": added, "modifiees": updated,
               "retirees": len(removed), "erreurs": errors, "extraits_calcules": chunks,
               "extraits_total": _mem["count"], "duree_s": round(time.time() - t0, 1), "le": vault._now()}
        _last_run.clear()
        _last_run.update(res)
        return res
    finally:
        _run_lock.release()


# ------------------------------------------------------------------ recherche
def chercher(question: str, univers: str = "", type_: str = "", projet: str = "", dossier: str = "", k: int = 8) -> dict:
    t0 = time.time()
    _load()
    if not _mem["docs"]:
        return {"question": question, "resultats": [], "conseil": "Index vide : le coffre ne contient pas encore de note, ou la premiere indexation est en cours (voir mind_etat)."}
    u = [x.strip().lower() for x in (univers or "").split(",") if x.strip() and x.strip().lower() != "tout"]
    ty, pr, dos = (type_ or "").strip().lower(), _clean(projet).lower(), (dossier or "").strip().strip("/")
    allowed = [i for i, m in enumerate(_mem["metas"])
               if (not u or m.get("univers") in u) and (not ty or m.get("type") == ty)
               and (not pr or (m.get("projet") or "").lower() == pr)
               and (not dos or m.get("chemin", "").startswith(dos + "/"))]
    if not allowed:
        return {"question": question, "resultats": [], "conseil": "Aucune note ne correspond a ces filtres (univers, type, projet, dossier)."}
    rrf: dict[int, float] = {}
    mode = "mots exacts seulement"
    qv = embed([question], query=True) if _mem["mat"] is not None else None
    if qv is not None and qv.shape[1] == _mem["mat"].shape[1]:
        ok = np.isin(_mem["rangs"], np.array(allowed, dtype=np.int64))
        sims = np.where(ok, _mem["mat"] @ qv[0], -2.0)
        for rank, j in enumerate(np.argsort(-sims)[: min(config.DENSE_K, int(ok.sum()))]):
            i = int(_mem["rangs"][int(j)])
            rrf[i] = rrf.get(i, 0) + 1.0 / (60 + rank)
        mode = "sens + mots exacts"
    if _mem["bm25"] is not None:
        scores = _mem["bm25"].get_scores(tokenize(question))
        best = sorted(((scores[i], i) for i in allowed if scores[i] > 0), reverse=True)[: config.BM25_K]
        for rank, (_, i) in enumerate(best):
            rrf[i] = rrf.get(i, 0) + 1.0 / (60 + rank)
    order = sorted(rrf, key=rrf.get, reverse=True)[:k]
    top = rrf[order[0]] if order else 1.0
    results = [{"chemin": m.get("chemin"), "titre": m.get("titre"), "section": m.get("section"), "univers": m.get("univers"),
                "type": m.get("type"), "projet": m.get("projet"), "modifie": m.get("modifie"),
                "pertinence": round(rrf[i] / top, 2), "texte": _mem["docs"][i]}
               for i in order for m in [_mem["metas"][i]]]
    return {"question": question, "mode": mode, "resultats": results, "duree_s": round(time.time() - t0, 2)}


def stats() -> dict:
    _load()
    by_u: dict[str, int] = {}
    notes = set()
    for m in _mem["metas"]:
        by_u[m.get("univers") or "?"] = by_u.get(m.get("univers") or "?", 0) + 1
        notes.add(m.get("chemin"))
    sans = len(_mem["docs"]) - (len(_mem["rangs"]) if _mem["rangs"] is not None else 0)
    return {"modele": config.EMBED_MODEL, "etat_modele": _model_state,
            "recherche": "sens + mots exacts" if _mem["mat"] is not None and model() is not None else "mots exacts seulement",
            "extraits_en_attente_de_vecteur": sans,
            "notes_indexees": len(notes), "extraits": len(_mem["docs"]), "extraits_par_univers": by_u,
            "dernier_passage": dict(_last_run)}
