"""Outil de fabrication : retire les commentaires des fichiers Python du paquet (jamais les chaines ni les docstrings),
et verifie que le programme obtenu est strictement identique (meme arbre syntaxique). Les sources commentees
restent dans l'archive des sources."""
import ast
import io
import sys
import tokenize


def sans_commentaires(src: str) -> str:
    lignes = src.split("\n")
    for t in reversed(list(tokenize.generate_tokens(io.StringIO(src).readline))):
        if t.type == tokenize.COMMENT:
            i, c = t.start[0] - 1, t.start[1]
            lignes[i] = lignes[i][:c].rstrip()
            if not lignes[i]:
                lignes[i] = None  # ligne qui ne contenait qu'un commentaire
    out = "\n".join(x for x in lignes if x is not None)
    assert ast.dump(ast.parse(out)) == ast.dump(ast.parse(src)), "le retrait des commentaires a modifie le programme"
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        s = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(sans_commentaires(s))
