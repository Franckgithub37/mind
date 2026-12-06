"""Lecture de l'en-tete YAML et decoupage des notes en extraits (titres Markdown, puis paragraphes)."""
from __future__ import annotations

import re

from . import config


def _front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not m:
        return {}, text
    meta = {}
    try:
        import yaml
        loaded = yaml.safe_load(m.group(1))
        if isinstance(loaded, dict):
            meta = loaded
    except Exception:
        for line in m.group(1).split("\n"):
            if ":" in line and not line.startswith((" ", "\t", "-")):
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def _clean(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = ", ".join(_clean(x) for x in v)
    s = str(v).strip().strip('"').strip("'")
    s = re.sub(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]", lambda m: m.group(1).split("/")[-1], s)
    return s[:200]


def _sections(body: str) -> list[tuple[str, str]]:
    """Coupe le corps par titres Markdown ; renvoie (chemin de titres, texte)."""
    out, path, buf = [], [], []
    in_code = False
    for line in body.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{1,6})\s+(.*\S)\s*$", line)
        if m:
            if "".join(buf).strip():
                out.append((" > ".join(path), "\n".join(buf).strip()))
            level = len(m.group(1))
            path = path[: level - 1] + [m.group(2).strip("# ")]
            buf = []
        else:
            buf.append(line)
    if "".join(buf).strip():
        out.append((" > ".join(path), "\n".join(buf).strip()))
    return out


def _units(p: str, maxi: int) -> list[str]:
    """Decoupe un bloc trop long : lignes (tableaux, listes), puis phrases, puis coupe franche."""
    out = []
    for line in p.split("\n"):
        if len(line) <= maxi:
            out.append(line)
            continue
        for s in re.split(r"(?<=[.!?;])\s+", line):
            while len(s) > maxi:
                out.append(s[:maxi])
                s = s[maxi:]
            if s:
                out.append(s)
    return out


def _pack(text: str) -> list[str]:
    target, maxi, overlap = config.CHUNK_TARGET, config.CHUNK_MAX, config.CHUNK_OVERLAP
    if len(text) <= maxi:
        return [text]
    pieces = []
    for p in (x for x in re.split(r"\n\s*\n", text) if x.strip()):
        if len(p) <= maxi:
            pieces.append(p)
            continue
        cur = ""  # paragraphe geant (tableau, liste, texte sans ligne vide) : regroupe ligne a ligne
        for u in _units(p, maxi):
            if cur and len(cur) + len(u) + 1 > target:
                pieces.append(cur)
                cur = u
            else:
                cur = (cur + "\n" + u) if cur else u
        if cur:
            pieces.append(cur)
    chunks, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) + 2 > target:
            chunks.append(cur)
            tail = cur[-overlap:]
            cur = (tail + "\n\n" + p) if len(tail) + len(p) + 2 <= maxi else p
        else:
            cur = (cur + "\n\n" + p) if cur else p
    if cur:
        chunks.append(cur)
    return chunks
