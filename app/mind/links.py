"""Liens [[...]] du coffre : resolution, retroliens, controle et reparation au deplacement.

Les liens sont du texte dans les notes ; ce module les rend fiables sans dependre d'aucune application :
- resolution a la maniere d'Obsidian (chemin complet, chemin relatif, suffixe de chemin, nom seul, sans casse) ;
- liens(note) : liens sortants, liens morts et retroliens d'une note (ex. tout ce qui est relie a un projet) ;
- verifier() : liste des liens morts du coffre et des noms de notes en double ;
- controler_projet() : refuse a l'ecriture une propriete projet: [[X]] qui ne mene a aucune note ;
- reparer_apres_deplacement() : reecrit les liens quand une note ou un dossier est deplace ou renomme.
_Corbeille/ et les dossiers caches sont ignores. Les liens situes dans du code (`...` ou ```...```) ne sont pas touches.
"""
from __future__ import annotations

import datetime as dt
import os
import re

from . import vault

RX = re.compile(r"\[\[([^\]\|#\n]+)(#[^\]\|\n]*)?(\|[^\]\n]*)?\]\]")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
EXCLUS = {"_Corbeille"}


def _files() -> list[str]:
    out = []
    for cur, dirs, fs in os.walk(vault.ROOT):
        rel_cur = vault._rel(cur)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (rel_cur == "." and d in EXCLUS))
        for f in sorted(fs):
            if not f.startswith(".") and ".tmp-ecriture" not in f:
                out.append(vault._rel(os.path.join(cur, f)))
    return out


class Index:
    def __init__(self, files: list[str] | None = None):
        self.files = _files() if files is None else list(files)
        self.set = set(self.files)
        self.by_name: dict[str, list[str]] = {}
        self._cache: dict[tuple, str | None] = {}
        for f in self.files:
            b = os.path.basename(f).lower()
            keys = {b}
            if b.endswith(".md"):
                keys.add(b[:-3])
            for k in keys:
                self.by_name.setdefault(k, []).append(f)

    def resolve(self, target: str, source: str = "") -> str | None:
        base = os.path.dirname(source)
        key = (target, base)
        if key not in self._cache:
            self._cache[key] = self._resolve(target, base)
        return self._cache[key]

    def _resolve(self, target: str, base: str) -> str | None:
        t = target.strip().replace("\\", "/").strip("/")
        if not t:
            return None
        cands = [t, t + ".md"]
        if "/" in t:
            for c in cands:
                if c in self.set:
                    return c
            for c in cands:  # relatif au dossier de la note source
                p = os.path.normpath(os.path.join(base, c)).replace(os.sep, "/")
                if p in self.set:
                    return p
            low = ["/" + c.lower() for c in cands]
            m = [f for f in self.files if any(("/" + f.lower()).endswith(x) for x in low)]
            return sorted(m, key=len)[0] if m else None
        m = self.by_name.get(t.lower(), [])
        if len(m) <= 1:
            return m[0] if m else None
        # nom en double : la note la plus proche de la note source
        pref = base + "/"
        return sorted(m, key=lambda f: (-len(os.path.commonprefix([f, pref])), len(f), f))[0]

    def md(self) -> list[str]:
        return [f for f in self.files if f.lower().endswith(".md")]

    def unique(self, rel: str) -> bool:
        return len(self.by_name.get(os.path.basename(rel).lower()[:-3], [])) == 1


def _read(rel: str) -> str:
    try:
        return open(os.path.join(vault.ROOT, rel), encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def _iter_links(text: str):
    spans = [m.span() for m in CODE.finditer(text)]
    for m in RX.finditer(text):
        if not any(a <= m.start() < b for a, b in spans):
            yield m


def _head(text: str) -> str:
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    return m.group(1) if m else ""


def _prop(head: str, key: str) -> str:
    m = re.search(r"^" + re.escape(key) + r"[ \t]*:[ \t]*(.*)$", head, re.M)
    return m.group(1).strip().strip('"').strip("'") if m else ""


def _titre(rel: str, text: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip()[:120] if m else os.path.splitext(os.path.basename(rel))[0]


def projets(idx: Index | None = None) -> list[str]:
    """Noms des fiches projet (notes dont la propriete type vaut projet)."""
    idx = idx or Index()
    out = set()
    for f in idx.md():
        if not f.startswith("90_Modeles/") and _prop(_head(_read(f)[:3000]), "type").lower() == "projet":
            out.add(os.path.basename(f)[:-3])
    return sorted(out)


def _trouver(idx: Index, note: str) -> str:
    n = (note or "").strip()
    if n.startswith("[[") and n.endswith("]]"):
        n = n[2:-2].split("|")[0].split("#")[0]
    r = idx.resolve(n)
    if not r:
        raise vault.VaultError(f"Note introuvable : {note}. Fiches projet existantes : {', '.join(projets(idx)) or 'aucune'}")
    return r


def liens(note: str, max_retroliens: int = 200) -> dict:
    """Liens sortants, liens morts et retroliens d'une note (nom seul ou chemin)."""
    idx = Index()
    cible = _trouver(idx, note)
    sortants, morts, vus = [], [], set()
    texte_cible = _read(cible) if cible.lower().endswith(".md") else ""
    for m in _iter_links(texte_cible):
        t = m.group(1).strip()
        if t in vus:
            continue
        vus.add(t)
        r = idx.resolve(t, cible)
        if r:
            sortants.append({"lien": t, "chemin": r})
        else:
            morts.append(t)
    entrants = []
    for f in idx.md():
        if f == cible:
            continue
        text = _read(f)
        if "[[" not in text:
            continue
        if any(idx.resolve(m.group(1), f) == cible for m in _iter_links(text)):
            h = _head(text)
            try:
                mod = dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(vault.ROOT, f))).strftime("%Y-%m-%d %H:%M")
            except OSError:
                mod = ""
            entrants.append({"chemin": f, "titre": _titre(f, text), "type": _prop(h, "type"),
                             "statut": _prop(h, "statut"), "modifie": mod})
    entrants.sort(key=lambda e: e["modifie"], reverse=True)
    return {"note": cible, "titre": _titre(cible, texte_cible), "nombre_retroliens": len(entrants),
            "retroliens": entrants[:max_retroliens], "liens_sortants": sortants, "liens_morts": morts}


def verifier(max_resultats: int = 100) -> dict:
    """Controle de coherence : liens morts du coffre, noms de notes en double."""
    idx = Index()
    total, morts = 0, []
    for f in idx.md():
        if f.startswith("90_Modeles/"):
            continue  # les gabarits contiennent des liens d'exemple
        text = _read(f)
        if "[[" not in text:
            continue
        for m in _iter_links(text):
            total += 1
            if not idx.resolve(m.group(1), f):
                morts.append({"note": f, "lien": m.group(1).strip()})
    doubles = {k: len(v) for k, v in idx.by_name.items()
               if len(v) > 1 and not os.path.splitext(k)[1] and all(x.lower().endswith(".md") for x in v)}
    return {"notes": len(idx.md()), "liens": total, "liens_morts": len(morts), "liste": morts[:max_resultats],
            "noms_en_double": dict(sorted(doubles.items(), key=lambda kv: -kv[1])), "fiches_projet": projets(idx)}


def controler_projet(chemin: str, contenu: str) -> None:
    """Refuse une note dont la propriete projet: [[X]] ne mene a aucune note du coffre."""
    m = RX.search(_prop(_head(contenu), "projet"))
    if not m:
        return
    t = m.group(1).strip()
    if os.path.splitext(os.path.basename(chemin))[0].lower() == t.split("/")[-1].lower():
        return  # c'est la fiche du projet elle-meme
    idx = Index()
    if idx.resolve(t, chemin):
        return
    raise vault.VaultError(
        f"Projet inconnu : [[{t}]]. Aucune note de ce nom dans le coffre, le lien serait mort. "
        f"Fiches projet existantes : {', '.join(projets(idx)) or 'aucune'}. "
        "Utiliser l'un de ces noms, ou creer d'abord la fiche du projet (propriete type: projet, nom de fichier unique) "
        "avec l'accord de l'utilisateur, ou retirer la propriete projet.")



def controler_nom(chemin: str, contenu: str) -> list[str]:
    """Nom de note unique : refuse une deuxieme fiche projet du meme nom, signale les autres homonymes."""
    if not chemin.lower().endswith(".md"):
        return []
    nom = os.path.basename(chemin)[:-3].lower()
    autres = [f for f in Index().md()
              if os.path.basename(f)[:-3].lower() == nom and f != chemin and not f.startswith("90_Modeles/")]
    if autres and _prop(_head(contenu), "type").lower() == "projet":
        raise vault.VaultError(
            f"Une note porte deja ce nom : {autres[0]}. Le nom d'une fiche projet doit etre unique dans le coffre, "
            "sinon les liens [[...]] deviennent ambigus. Choisir un nom plus precis.")
    return autres


def _cible_ecrite(idx: Index, rel: str) -> str:
    """Forme la plus durable d'un lien vers rel : nom seul s'il est unique, sinon chemin complet."""
    if rel.lower().endswith(".md"):
        return os.path.basename(rel)[:-3] if idx.unique(rel) else rel[:-3]
    return os.path.basename(rel) if len(idx.by_name.get(os.path.basename(rel).lower(), [])) == 1 else rel


def _ecrire(rel: str, text: str) -> None:
    p = os.path.join(vault.ROOT, rel)
    tmp = p + ".tmp-ecriture"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, p)


def _reecrire(text: str, fn) -> tuple[str, int]:
    out, last, n = [], 0, 0
    for m in _iter_links(text):
        new = fn(m)
        if new is not None and new != m.group(1):
            out.append(text[last:m.start()] + "[[" + new + (m.group(2) or "") + (m.group(3) or "") + "]]")
            last = m.end()
            n += 1
    return ("".join(out) + text[last:], n) if n else (text, 0)


def reparer_apres_deplacement(ancien: str, nouveau: str, etait_dossier: bool) -> dict:
    """A appeler apres un deplacement : reecrit les liens qui ne menent plus a la bonne note."""
    idx = Index()
    if etait_dossier:
        moved = {ancien + f[len(nouveau):]: f for f in idx.files if f.startswith(nouveau + "/")}
    else:
        moved = {ancien: nouveau} if nouveau in idx.set else {}
    if not moved:
        return {"liens_corriges": 0, "notes_modifiees": []}
    new_to_old = {n: o for o, n in moved.items()}
    avant = Index(sorted((idx.set - set(moved.values())) | set(moved)))
    total, touched = 0, []
    for f in idx.md():
        text = _read(f)
        if "[[" not in text:
            continue
        src_avant = new_to_old.get(f, f)

        def fn(m, f=f, src_avant=src_avant):
            t = m.group(1)
            r_avant = avant.resolve(t, src_avant)
            if r_avant is None:
                return None  # deja mort avant : on n'y touche pas
            attendu = moved.get(r_avant, r_avant)
            if idx.resolve(t, f) == attendu:
                return None
            return _cible_ecrite(idx, attendu)

        new_text, n = _reecrire(text, fn)
        if n:
            _ecrire(f, new_text)
            total += n
            touched.append(f)
    if total:
        vault._audit("reparer_liens", source=ancien, destination=nouveau, liens=total, notes=len(touched))
    return {"liens_corriges": total, "notes_modifiees": touched}


def remplacer_cible(ancienne: str, nouvelle: str) -> dict:
    """Reecrit tous les liens [[ancienne]] en [[nouvelle]] (nom exact, sans casse). Maintenance."""
    idx = Index()
    total, touched = 0, []
    for f in idx.md():
        text = _read(f)
        if "[[" not in text:
            continue
        new_text, n = _reecrire(text, lambda m: nouvelle if m.group(1).strip().lower() == ancienne.lower() else None)
        if n:
            _ecrire(f, new_text)
            total += n
            touched.append(f)
    if total:
        vault._audit("remplacer_cible", ancienne=ancienne, nouvelle=nouvelle, liens=total, notes=len(touched))
    return {"liens_corriges": total, "notes_modifiees": touched}
