"""Acces au coffre de notes de MIND (/coffre dans le conteneur, /opt/mind/coffre sur la VM).

Regles de securite :
- tout chemin est relatif au coffre ; impossible d'en sortir (.., liens symboliques, chemins absolus) ;
- aucune suppression : une note retiree est deplacee dans _Corbeille/ ;
- les fichiers et dossiers caches (.git...) ne sont ni listes ni modifiables ;
- une note n'est pas ecrasee si elle a change depuis sa lecture (empreinte sha256 facultative) ;
- chaque ecriture est journalisee hors du coffre ; l'historique complet est tenu par Git sur la VM.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import unicodedata

ROOT = os.path.realpath(os.environ.get("VAULT_DIR", "/coffre"))
AUDIT = os.environ.get("VAULT_AUDIT", "/data/auth/journal_coffre.log")
CARTE = "00_CARTE.md"
TEXT_EXT = {".md", ".txt", ".csv", ".json", ".yml", ".yaml", ".canvas", ".base", ".html", ".tsv"}
MAX_TEXT = 2_000_000


class VaultError(ValueError):
    pass


def _now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _audit(action: str, **kw):
    try:
        os.makedirs(os.path.dirname(AUDIT), exist_ok=True)
        with open(AUDIT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": _now(), "action": action, **kw}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _rel(path: str) -> str:
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def resolve(rel: str, must_exist: bool = False) -> str:
    rel = (rel or "").strip().replace("\\", "/").lstrip("/")
    if any(part.startswith(".") and part != "." for part in rel.split("/") if part):
        raise VaultError("Chemins caches interdits (.git...)")
    full = os.path.realpath(os.path.join(ROOT, rel))
    if full != ROOT and not full.startswith(ROOT + os.sep):
        raise VaultError("Chemin hors du coffre")
    if must_exist and not os.path.exists(full):
        raise VaultError(f"Introuvable : {rel}")
    return full


def carte() -> dict:
    p = resolve(CARTE)
    if not os.path.exists(p):
        raise VaultError("00_CARTE.md absent du coffre")
    return {"chemin": CARTE, "contenu": open(p, encoding="utf-8").read()}


def lister(chemin: str = "", profondeur: int = 1) -> dict:
    base = resolve(chemin, must_exist=True)
    if not os.path.isdir(base):
        raise VaultError("Ce chemin n'est pas un dossier")
    out = []
    base_depth = base.rstrip(os.sep).count(os.sep)
    for cur, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        depth = cur.rstrip(os.sep).count(os.sep) - base_depth
        if depth >= profondeur:
            dirs[:] = []
        for d in dirs:
            out.append({"chemin": _rel(os.path.join(cur, d)) + "/", "type": "dossier"})
        for f in sorted(files):
            if f.startswith("."):
                continue
            p = os.path.join(cur, f)
            st = os.stat(p)
            out.append({"chemin": _rel(p), "type": "fichier", "taille": st.st_size,
                        "modifie": dt.datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds")})
        if len(out) > 2000:
            break
    out.sort(key=lambda e: e["chemin"])
    return {"dossier": _rel(base) if base != ROOT else "", "entrees": out[:2000], "tronque": len(out) > 2000}


def lire(chemin: str, debut: int = 1, lignes: int = 600) -> dict:
    p = resolve(chemin, must_exist=True)
    if os.path.isdir(p):
        raise VaultError("C'est un dossier : utiliser mind_lister")
    if os.path.splitext(p)[1].lower() not in TEXT_EXT:
        raise VaultError("Ce fichier n'est pas un fichier texte lisible")
    text = open(p, encoding="utf-8", errors="replace").read()
    all_lines = text.split("\n")
    debut = max(1, debut)
    sel = all_lines[debut - 1: debut - 1 + lignes]
    return {"chemin": _rel(p), "lignes_totales": len(all_lines), "debut": debut, "fin": debut - 1 + len(sel),
            "contenu": "\n".join(sel), "sha256": _sha(text)}


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def rechercher(texte: str, dossier: str = "", max_resultats: int = 30) -> dict:
    base = resolve(dossier, must_exist=True)
    termes = [_fold(t) for t in re.split(r"\s+", texte.strip()) if t]
    if not termes:
        raise VaultError("Texte de recherche vide")
    res = []
    for cur, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.startswith(".") or os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            p = os.path.join(cur, f)
            try:
                content = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            folded, name = _fold(content), _fold(_rel(p))
            if not all(t in folded or t in name for t in termes):
                continue
            score = sum(folded.count(t) for t in termes) + 5 * sum(t in name for t in termes)
            extraits = []
            for i, line in enumerate(content.split("\n")):
                if any(t in _fold(line) for t in termes):
                    extraits.append({"ligne": i + 1, "texte": line.strip()[:240]})
                    if len(extraits) >= 3:
                        break
            res.append({"chemin": _rel(p), "score": score, "extraits": extraits})
    res.sort(key=lambda r: -r["score"])
    return {"requete": texte, "dossier": dossier, "nombre": len(res), "resultats": res[:max_resultats]}


def _check_ext(p: str):
    ext = os.path.splitext(p)[1].lower()
    if ext not in TEXT_EXT:
        raise VaultError(f"Extension non autorisee : {ext or '(aucune)'}. Les notes sont des fichiers .md")


def _check_sha(p: str, sha256_attendu: str):
    if sha256_attendu and os.path.exists(p):
        actuel = _sha(open(p, encoding="utf-8", errors="replace").read())
        if actuel != sha256_attendu.strip()[:16]:
            raise VaultError("La note a change depuis sa lecture (empreinte differente) : la relire avec mind_lire "
                             "puis refaire la modification, pour ne rien ecraser.")


def _write(p: str, text: str):
    tmp = p + ".tmp-ecriture"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, p)


def ecrire(chemin: str, contenu: str, mode: str = "creer", sha256_attendu: str = "") -> dict:
    p = resolve(chemin)
    _check_ext(p)
    if os.path.isdir(p):
        raise VaultError("C'est un dossier")
    if _rel(p).startswith("_Corbeille/"):
        raise VaultError("On n'ecrit pas dans la corbeille")
    if len(contenu.encode("utf-8")) > MAX_TEXT:
        raise VaultError("Contenu trop volumineux (2 Mo maximum)")
    if mode not in ("creer", "remplacer", "ajouter"):
        raise VaultError("mode doit valoir creer, remplacer ou ajouter")
    exists = os.path.exists(p)
    homonymes: list[str] = []
    if mode == "creer" and exists:
        raise VaultError("La note existe deja : utiliser mode=ajouter, mode=remplacer ou mind_modifier")
    if mode in ("creer", "remplacer") and p.lower().endswith(".md"):
        from . import links
        links.controler_projet(_rel(p), contenu)  # refuse projet: [[X]] si X ne mene a aucune note
        if not exists:
            homonymes = links.controler_nom(_rel(p), contenu)
    _check_sha(p, sha256_attendu)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if mode == "ajouter" and exists:
        prev = open(p, encoding="utf-8").read()
        contenu = prev + ("" if prev.endswith("\n") or not prev else "\n") + contenu
    _write(p, contenu)
    _audit("ecrire", chemin=_rel(p), mode=mode, octets=len(contenu.encode("utf-8")))
    res = {"chemin": _rel(p), "mode": mode, "existait": exists, "taille": os.path.getsize(p), "sha256": _sha(contenu)}
    if homonymes:
        res["attention"] = ("D'autres notes portent le meme nom : " + ", ".join(homonymes[:5])
                            + ". Un lien [[nom]] vers elles sera ambigu : preferer un nom unique.")
    return res


def modifier(chemin: str, ancien: str, nouveau: str, sha256_attendu: str = "") -> dict:
    p = resolve(chemin, must_exist=True)
    _check_ext(p)
    _check_sha(p, sha256_attendu)
    text = open(p, encoding="utf-8").read()
    n = text.count(ancien)
    if n != 1:
        raise VaultError(f"Le texte a remplacer doit apparaitre exactement une fois (trouve {n} fois)")
    text = text.replace(ancien, nouveau)
    _write(p, text)
    _audit("modifier", chemin=_rel(p))
    return {"chemin": _rel(p), "modifie": True, "sha256": _sha(text)}


def creer_dossier(chemin: str) -> dict:
    p = resolve(chemin)
    os.makedirs(p, exist_ok=True)
    _audit("creer_dossier", chemin=_rel(p))
    return {"chemin": _rel(p) + "/"}


def deplacer(source: str, destination: str) -> dict:
    s = resolve(source, must_exist=True)
    d = resolve(destination)
    if s == ROOT:
        raise VaultError("Impossible de deplacer la racine")
    if os.path.exists(d):
        raise VaultError("La destination existe deja")
    if d.startswith(s + os.sep):
        raise VaultError("Impossible de deplacer un dossier dans lui-meme")
    os.makedirs(os.path.dirname(d), exist_ok=True)
    src, dst, etait_dossier = _rel(s), _rel(d), os.path.isdir(s)
    shutil.move(s, d)
    _audit("deplacer", source=src, destination=dst)
    res = {"source": src, "destination": dst}
    if not dst.startswith("_Corbeille/"):
        try:  # les liens [[...]] vers ce qui vient de bouger sont reecrits
            from . import links
            res.update(links.reparer_apres_deplacement(src, dst, etait_dossier))
        except Exception as e:
            res["liens_non_corriges"] = str(e)[:200]
    return res


def corbeille(chemin: str) -> dict:
    s = resolve(chemin, must_exist=True)
    if _rel(s) in (CARTE, "_Corbeille") or _rel(s).startswith("_Corbeille/"):
        raise VaultError("Cet element ne va pas a la corbeille")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    d = os.path.join(ROOT, "_Corbeille", f"{stamp}_{os.path.basename(s.rstrip(os.sep))}")
    return deplacer(_rel(s), _rel(d))
