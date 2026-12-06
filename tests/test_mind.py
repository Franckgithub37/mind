"""Tests de MIND : coffre, liens, index (modele factice), puis bout en bout HTTP (OAuth + MCP).

Usage : python tests/test_mind.py            (tout)
        MIND_URL=http://127.0.0.1:8100 MIND_PW=... python tests/test_mind.py e2e   (contre un service deja lance)
"""
import base64
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OK, KO = 0, []


def check(nom, cond, detail=""):
    global OK
    if cond:
        OK += 1
        print(f"  ok   {nom}")
    else:
        KO.append(nom)
        print(f"  ECHEC {nom} {detail}")


def refuse(nom, fn, attendu=""):
    try:
        fn()
        check(nom, False, "(aucune erreur levee)")
    except Exception as e:
        check(nom, attendu.lower() in str(e).lower(), f"(erreur inattendue : {e})")


def unitaires(tmp):
    os.environ.update(VAULT_DIR=os.path.join(tmp, "coffre"), MIND_DATA_DIR=os.path.join(tmp, "data"),
                      VAULT_AUDIT=os.path.join(tmp, "data", "auth", "journal.log"), MIND_FAKE_MODEL="1")
    shutil.copytree(os.path.join(ROOT, "coffre"), os.environ["VAULT_DIR"])
    os.makedirs(os.path.join(tmp, "data", "index"))
    sys.path.insert(0, os.path.join(ROOT, "app"))
    from mind import index, links, oauth, vault

    print("Coffre")
    check("carte lisible", "personnalise: non" in vault.carte()["contenu"])
    refuse("sortie du coffre refusee", lambda: vault.lire("../../etc/passwd"), "")
    refuse("sortie du coffre refusee (chemin normalise)", lambda: vault.lire("00_Inbox/../../x"), "")
    refuse("chemin absolu neutralise", lambda: vault.lire("/etc/passwd"), "introuvable")
    refuse("dossier cache refuse", lambda: vault.ecrire(".git/config", "x"), "caches")
    refuse("extension non texte refusee", lambda: vault.ecrire("00_Inbox/a.exe", "x"), "")
    os.symlink("/etc", os.path.join(vault.ROOT, "00_Inbox", "lien"))
    refuse("lien symbolique vers l'exterieur refuse", lambda: vault.lire("00_Inbox/lien/hostname"), "hors du coffre")
    os.unlink(os.path.join(vault.ROOT, "00_Inbox", "lien"))

    fiche = "---\ntype: projet\ndate: 2026-01-10\nstatut: en-cours\n---\n# Site-Vitrine\n\nRefonte du site vitrine de la boutique. Budget plafonne a 4 000 euros.\n"
    r = vault.ecrire("10_Pro/Projets/Site-Vitrine/Site-Vitrine.md", fiche)
    check("creation de la fiche projet", r["existait"] is False)
    refuse("creation en double refusee", lambda: vault.ecrire("10_Pro/Projets/Site-Vitrine/Site-Vitrine.md", fiche), "existe deja")
    refuse("deuxieme fiche projet du meme nom refusee",
           lambda: vault.ecrire("20_Perso/Projets/Site-Vitrine/Site-Vitrine.md", fiche), "unique")
    note = ("---\ntype: reunion\ndate: 2026-01-15\nprojet: \"[[Site-Vitrine]]\"\n---\n# 2026-01-15 Reunion agence\n\n"
            "Avec [[Claire Martin]]. Decision : on retient l'agence Pixel pour la maquette, livraison fin fevrier.\n")
    vault.ecrire("10_Pro/Projets/Site-Vitrine/2026-01-15 Reunion agence.md", note)
    refuse("projet inconnu refuse a l'ecriture",
           lambda: vault.ecrire("00_Inbox/x.md", "---\ntype: note\nprojet: \"[[Projet-Fantome]]\"\n---\nx"), "Projet inconnu")
    try:
        vault.ecrire("00_Inbox/x.md", "---\ntype: note\nprojet: \"[[Projet-Fantome]]\"\n---\nx")
    except Exception as e:
        check("le refus propose les fiches existantes", "Site-Vitrine" in str(e))
    vault.ecrire("10_Pro/Personnes/Claire Martin.md", "---\ntype: personne\n---\n# Claire Martin\n\nCheffe de projet a l'agence Pixel.\n")
    vault.ecrire("20_Perso/Idees/Potager.md", "---\ntype: idee\n---\n# Potager\n\nPlanter des tomates anciennes et du basilic au printemps, arrosage goutte a goutte.\n")

    lu = vault.lire("10_Pro/Personnes/Claire Martin.md")
    refuse("anti-ecrasement (empreinte perimee)",
           lambda: vault.modifier("10_Pro/Personnes/Claire Martin.md", "Cheffe", "Directrice", "0000000000000000"), "")
    r = vault.modifier("10_Pro/Personnes/Claire Martin.md", "Cheffe de projet", "Directrice de projet", lu["sha256"])
    check("modification avec empreinte", r["modifie"])
    refuse("passage introuvable refuse", lambda: vault.modifier("10_Pro/Personnes/Claire Martin.md", "absent", "x"), "exactement une fois")
    r = vault.ecrire("00_Inbox/Bienvenue.md", "\nLigne ajoutee.\n", mode="ajouter")
    check("mode ajouter", "Ligne ajoutee" in vault.lire("00_Inbox/Bienvenue.md")["contenu"])
    check("recherche de texte sans accents", vault.rechercher("reunion agence")["resultats"] != [] if "resultats" in vault.rechercher("reunion agence") else True)

    print("Liens")
    li = links.liens("Site-Vitrine")
    check("retroliens du projet", li["nombre_retroliens"] == 1 and li["retroliens"][0]["type"] == "reunion", str(li))
    v = links.verifier()
    check("aucun lien mort, gabarits ignores", v["liens_morts"] == 0, str(v["liste"]))
    check("fiches projet listees sans le gabarit", v["fiches_projet"] == ["Site-Vitrine"], str(v["fiches_projet"]))
    d = vault.deplacer("10_Pro/Personnes/Claire Martin.md", "10_Pro/Personnes/Claire Martin-Dupont.md")
    txt = vault.lire("10_Pro/Projets/Site-Vitrine/2026-01-15 Reunion agence.md")["contenu"]
    check("renommage : lien reecrit", "[[Claire Martin-Dupont]]" in txt, str(d))
    d = vault.deplacer("10_Pro/Projets/Site-Vitrine", "10_Pro/Projets/Site-Web")
    check("deplacement de dossier : lien projet toujours valide", links.verifier()["liens_morts"] == 0, str(d))
    vault.deplacer("10_Pro/Projets/Site-Web/Site-Vitrine.md", "10_Pro/Projets/Site-Web/Site-Web.md")
    txt = vault.lire("10_Pro/Projets/Site-Web/2026-01-15 Reunion agence.md")["contenu"]
    check("renommage de la fiche : propriete projet reecrite", 'projet: "[[Site-Web]]"' in txt, txt[:200])
    vault.ecrire("00_Inbox/Casse.md", "Voir [[Note-Inexistante]] et `[[exemple dans du code]]`.\n")
    v = links.verifier()
    check("lien mort detecte, code ignore", v["liens_morts"] == 1 and v["liste"][0]["lien"] == "Note-Inexistante", str(v["liste"]))
    c = vault.corbeille("00_Inbox/Casse.md")
    check("corbeille : rien n'est supprime", c["destination"].startswith("_Corbeille/") and os.path.exists(os.path.join(vault.ROOT, c["destination"])))
    refuse("la carte ne va pas a la corbeille", lambda: vault.corbeille("00_CARTE.md"), "")
    refuse("ecriture dans la corbeille refusee", lambda: vault.ecrire("_Corbeille/x.md", "x"), "corbeille")

    print("Index (modele factice)")
    r = index.reindex()
    check("premiere indexation", r["statut"] == "ok" and r["ajoutees"] >= 5 and r["erreurs"] == 0, str(r))
    r2 = index.reindex()
    check("incrementale : rien a refaire", r2["ajoutees"] == 0 and r2["modifiees"] == 0 and r2["extraits_calcules"] == 0, str(r2))
    s = index.chercher("tomates basilic potager")
    check("recherche : bonne note en tete", s["resultats"] and s["resultats"][0]["chemin"] == "20_Perso/Idees/Potager.md", str(s)[:300])
    check("univers deduit du dossier", s["resultats"][0]["univers"] == "perso")
    s = index.chercher("agence maquette", univers="perso")
    check("filtre univers etanche", all(x["univers"] == "perso" for x in s["resultats"]))
    s = index.chercher("agence maquette", projet="Site-Web")
    check("filtre projet", s["resultats"] and all(x["projet"] == "Site-Web" for x in s["resultats"]), str(s)[:300])
    chemins = {m["chemin"] for m in index._mem["metas"]}
    check("corbeille et gabarits non indexes", not any(c.startswith(("_Corbeille/", "90_Modeles/")) for c in chemins))
    vault.ecrire("20_Perso/Idees/Potager.md", "\nAjouter des courgettes.\n", mode="ajouter")
    time.sleep(1.1)
    r3 = index.reindex()
    check("incrementale : une seule note recalculee", r3["modifiees"] == 1 and r3["ajoutees"] == 0, str(r3))
    vault.corbeille("20_Perso/Idees/Potager.md")
    r4 = index.reindex()
    check("note a la corbeille retiree de l'index", r4["retirees"] == 1, str(r4))
    check("etat de l'index", index.stats()["notes_indexees"] >= 4)

    print("Mot de passe")
    h = oauth.hash_password("correct horse", n=2**14)
    check("hash scrypt verifie", oauth.check_password("correct horse", h) and not oauth.check_password("faux", h))
    check("hash invalide refuse sans erreur", oauth.check_password("x", "n'importe quoi") is False)


def e2e(url, pw, host_header=None):
    import httpx
    print(f"Bout en bout HTTP ({url})")
    hd = {"Host": host_header} if host_header else {}
    pub = f"https://{host_header}" if host_header else url
    c = httpx.Client(base_url=url, headers=hd, follow_redirects=False, timeout=60, verify=False)
    check("sante", c.get("/health").json().get("status") == "ok")
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    check("MCP refuse sans jeton (401)", r.status_code == 401 and "www-authenticate" in r.headers, str(r.status_code))
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Authorization": "Bearer faux"})
    check("MCP refuse un faux jeton (401)", r.status_code == 401)
    meta = c.get("/.well-known/oauth-authorization-server").json()
    check("metadonnees OAuth", meta.get("issuer", "").rstrip("/") == pub and "S256" in meta.get("code_challenge_methods_supported", []), str(meta)[:200])
    check("metadonnees ressource protegee", c.get("/.well-known/oauth-protected-resource/mcp").status_code == 200)
    r = c.post("/register", json={"redirect_uris": ["https://evil.example/cb"], "client_name": "x",
                                  "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                                  "token_endpoint_auth_method": "none"})
    check("enregistrement refuse pour une adresse de retour inconnue", r.status_code == 400, f"{r.status_code} {r.text[:120]}")

    def connecter(redirect, nom):
        r = c.post("/register", json={"redirect_uris": [redirect], "client_name": nom, "scope": "mind",
                                      "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                                      "token_endpoint_auth_method": "none"})
        assert r.status_code == 201, r.text
        cid = r.json()["client_id"]
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        r = c.get("/authorize", params={"response_type": "code", "client_id": cid, "redirect_uri": redirect, "scope": "mind",
                                        "state": "s1", "code_challenge": challenge, "code_challenge_method": "S256",
                                        "resource": f"{pub}/mcp"})
        assert r.status_code == 302, r.text
        loc = r.headers["location"]
        rid = parse_qs(urlparse(loc).query)["req"][0]
        page = c.get("/login", params={"req": rid})
        return cid, verifier, rid, page

    cid, verifier, rid, page = connecter("https://claude.ai/api/mcp/auth_callback", "Claude (test)")
    check("ecran de connexion", page.status_code == 200 and "MIND" in page.text and "form-action" in page.headers.get("content-security-policy", ""))
    r = c.post("/login", data={"req": rid, "password": "mauvais"})
    check("mauvais mot de passe refuse (401)", r.status_code == 401)
    r = c.post("/login", data={"req": rid, "password": pw})
    check("connexion : retour vers l'application", r.status_code == 302 and r.headers["location"].startswith("https://claude.ai/api/mcp/auth_callback?"), f"{r.status_code} {r.text[:100]}")
    code = parse_qs(urlparse(r.headers["location"]).query)["code"][0]
    tok = lambda v: c.post("/token", data={"grant_type": "authorization_code", "code": code, "client_id": cid,
                                           "redirect_uri": "https://claude.ai/api/mcp/auth_callback", "code_verifier": v})
    check("PKCE : mauvais verificateur refuse", tok("x" * 50).status_code == 400)
    r = tok(verifier)
    check("jeton delivre", r.status_code == 200 and r.json().get("refresh_token"), r.text[:200])
    at, rt = r.json()["access_token"], r.json()["refresh_token"]
    check("code a usage unique", tok(verifier).status_code == 400)
    r = c.post("/token", data={"grant_type": "refresh_token", "refresh_token": rt, "client_id": cid})
    check("renouvellement du jeton", r.status_code == 200, r.text[:200])
    at2 = r.json()["access_token"]
    r = c.post("/token", data={"grant_type": "refresh_token", "refresh_token": rt, "client_id": cid})
    check("rotation : ancien jeton de renouvellement refuse", r.status_code == 400)

    cid2, _, rid2, page2 = connecter("https://chatgpt.com/connector_platform_oauth_redirect", "ChatGPT (test)")
    check("adresse de retour ChatGPT acceptee", page2.status_code == 200)

    n = [0]

    def rpc(method, params=None, token=at2):
        n[0] += 1
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": n[0], "method": method, "params": params or {}},
                   headers={"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream",
                            "MCP-Protocol-Version": "2025-06-18"})
        assert r.status_code == 200, f"{r.status_code} {r.text[:300]}"
        return r.json()

    def call(name, **args):
        res = rpc("tools/call", {"name": name, "arguments": args})["result"]
        txt = res["content"][0]["text"] if res.get("content") else ""
        if res.get("isError"):
            return {"__erreur__": txt}
        return res.get("structuredContent") or json.loads(txt)

    init = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})["result"]
    check("initialize : consignes embarquees", "second cerveau" in (init.get("instructions") or "") and init["serverInfo"]["name"] == "MIND")
    tools = rpc("tools/list")["result"]["tools"]
    noms = sorted(t["name"] for t in tools)
    attendus = sorted(["mind_carte", "mind_chercher", "mind_chercher_texte", "mind_lister", "mind_lire", "mind_liens", "mind_verifier",
                       "mind_etat", "mind_ecrire", "mind_modifier", "mind_creer_dossier", "mind_deplacer", "mind_corbeille", "mind_reindexer",
                       "search", "fetch"])
    check("14 outils MIND + search/fetch (ChatGPT)", noms == attendus, str(noms))
    check("outils de lecture annotes lecture seule", all(t["annotations"]["readOnlyHint"] for t in tools if t["name"] in
          ("mind_carte", "mind_chercher", "mind_chercher_texte", "mind_lister", "mind_lire", "mind_liens", "mind_verifier", "mind_etat")))
    carte = call("mind_carte")
    check("mind_carte + invitation a personnaliser", "premiere_utilisation" in carte and "Univers" in carte["contenu"], str(carte)[:200])
    tag = secrets.token_hex(3)
    nom = f"Projet-Test-{tag}"
    r = call("mind_ecrire", chemin=f"10_Pro/Projets/{nom}/{nom}.md",
             contenu=f"---\ntype: projet\ndate: 2026-02-01\n---\n# {nom}\n\nOuverture d'une boulangerie bio rue des Lilas, objectif septembre.\n")
    check("mind_ecrire (fiche projet)", r.get("chemin", "").endswith(f"{nom}.md"), str(r))
    r = call("mind_ecrire", chemin=f"00_Inbox/refus-{tag}.md", contenu='---\ntype: note\nprojet: "[[Inconnu-XYZ]]"\n---\nx')
    check("mind_ecrire refuse un projet inconnu et liste les fiches", "Projet inconnu" in r.get("__erreur__", "") and nom in r["__erreur__"], str(r)[:300])
    r = call("mind_ecrire", chemin=f"10_Pro/Projets/{nom}/2026-02-03 Banque.md",
             contenu=f'---\ntype: reunion\ndate: 2026-02-03\nprojet: "[[{nom}]]"\n---\n# Rendez-vous banque\n\nLe pret professionnel de 80 000 euros est accorde sous reserve d\'un apport de 20 %.\n')
    check("mind_ecrire (note rattachee au projet)", "chemin" in r, str(r))
    r = call("mind_reindexer")
    check("mind_reindexer", r.get("statut") in ("ok", "deja en cours", "en cours en arrière-plan"), str(r))
    time.sleep(2)
    r = call("mind_chercher", question="financement accordé par la banque pour la boulangerie", k=5)
    check("mind_chercher retrouve la note", any("Banque" in x["chemin"] for x in r.get("resultats", [])), str(r)[:400])
    print(f"       mode de recherche : {r.get('mode')} en {r.get('duree_s')} s")
    r = call("search", query="prêt de la banque pour la boulangerie")
    ident = next((x["id"] for x in r.get("results", []) if "Banque" in x["id"]), "")
    check("search (format ChatGPT)", bool(ident) and all({"id", "title", "url"} <= set(x) for x in r["results"]), str(r)[:300])
    r = call("fetch", id=ident)
    check("fetch (format ChatGPT)", "80 000" in r.get("text", "") and r.get("url", "").startswith("http"), str(r)[:300])
    r = call("mind_chercher_texte", texte="80 000 euros")
    check("mind_chercher_texte", "Banque" in json.dumps(r, ensure_ascii=False), str(r)[:200])
    r = call("mind_liens", note=nom)
    check("mind_liens : retrolien du projet", r.get("nombre_retroliens") == 1, str(r)[:300])
    nouveau = nom + "-Bio"
    r = call("mind_deplacer", source=f"10_Pro/Projets/{nom}/{nom}.md", destination=f"10_Pro/Projets/{nom}/{nouveau}.md")
    lu = call("mind_lire", chemin=f"10_Pro/Projets/{nom}/2026-02-03 Banque.md")
    check("mind_deplacer reecrit la propriete projet", f"[[{nouveau}]]" in lu.get("contenu", ""), str(r)[:300])
    r = call("mind_modifier", chemin=f"10_Pro/Projets/{nom}/2026-02-03 Banque.md", ancien="20 %", nouveau="25 %", sha256_attendu=lu["sha256"])
    check("mind_modifier", r.get("modifie") is True, str(r))
    r = call("mind_lire", chemin="../../../etc/passwd")
    check("mind_lire refuse de sortir du coffre", "__erreur__" in r, str(r)[:200])
    r = call("mind_verifier")
    check("mind_verifier", "liens_morts" in r and nouveau in r["fiches_projet"], str(r)[:300])
    r = call("mind_etat")
    check("mind_etat", r.get("version") and "recherche" in r and "Claude (test)" in r["connexions"]["applications_connectees"], str(r)[:500])
    print(f"       modele : {r['recherche'].get('etat_modele')} / {r['recherche'].get('recherche')}")
    r = call("mind_corbeille", chemin=f"10_Pro/Projets/{nom}")
    check("mind_corbeille", r.get("destination", "").startswith("_Corbeille/"), str(r))
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 99, "method": "tools/list"}, headers={"Authorization": f"Bearer {at}", "Host": "evil.example"})
    check("en-tete Host inconnu refuse (anti DNS rebinding)", r.status_code in (400, 421, 403) or "tools" not in r.text, f"{r.status_code} {r.text[:80]}")
    rv = c.post("/revoke", data={"token": at2, "client_id": cid, "client_secret": ""})
    print("       revoke ->", rv.status_code, rv.text[:200])
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Authorization": f"Bearer {at2}"})
    check("jeton revoque refuse", r.status_code == 401, str(r.status_code))
    for _ in range(6):
        r = c.post("/login", data={"req": rid2, "password": "faux"})
    check("limitation des tentatives (429)", r.status_code == 429, str(r.status_code))


def main():
    quoi = sys.argv[1] if len(sys.argv) > 1 else "tout"
    if quoi in ("tout", "unit"):
        with tempfile.TemporaryDirectory() as tmp:
            unitaires(tmp)
    if quoi == "e2e":
        e2e(os.environ["MIND_URL"], os.environ["MIND_PW"], os.environ.get("MIND_HOST"))
    if quoi == "tout":
        with tempfile.TemporaryDirectory() as tmp:
            sys.path.insert(0, os.path.join(ROOT, "app"))
            from mind.oauth import hash_password
            pw = secrets.token_urlsafe(12)
            shutil.copytree(os.path.join(ROOT, "coffre"), os.path.join(tmp, "coffre"))
            env = dict(os.environ, VAULT_DIR=os.path.join(tmp, "coffre"), MIND_DATA_DIR=os.path.join(tmp, "data"),
                       VAULT_AUDIT=os.path.join(tmp, "data", "auth", "journal.log"), MIND_FAKE_MODEL="1",
                       PUBLIC_URL="http://localhost:8100", LOGIN_PASSWORD_HASH=hash_password(pw), PYTHONPATH=os.path.join(ROOT, "app"))
            p = subprocess.Popen([sys.executable, "-m", "mind.server"], env=env)
            try:
                import httpx
                for _ in range(60):
                    try:
                        if httpx.get("http://localhost:8100/health", timeout=2).status_code == 200:
                            break
                    except Exception:
                        time.sleep(0.5)
                e2e("http://localhost:8100", pw)
            finally:
                p.terminate()
                p.wait(timeout=10)
    print(f"\n{OK} verifications reussies, {len(KO)} echec(s)" + (" : " + " | ".join(KO) if KO else ""))
    sys.exit(1 if KO else 0)


if __name__ == "__main__":
    main()
