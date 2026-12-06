# Développement

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp==1.30.0" uvicorn python-multipart numpy rank-bm25 pyyaml httpx
.venv/bin/python tests/test_mind.py     # unitaires + bout en bout local (modèle factice)
./build.sh                              # fabrique mind-install.sh (racine et skill)
```

Essai complet sans serveur réel (Docker requis ; `MIND_TEST=1` empêche toute modification du système) :

```bash
MIND_TEST=1 MIND_DIR=/opt/mind-test MIND_ACCES=/opt/mind-test/ACCES.txt MIND_LOG=/tmp/mind-install.log bash mind-install.sh
MIND_URL=https://localhost MIND_PW="<mot de passe de ACCES.txt>" .venv/bin/python tests/test_mind.py e2e
```

Mode docker en essai : ajouter `MIND_MODE=docker`, puis tester avec `MIND_URL=http://127.0.0.1:8100 MIND_HOST=localhost`.

Attention : sans `MIND_TEST=1`, le script installe réellement.

## Publier une version

1. Modifier, lancer les tests.
2. Changer `VERSION` (fichier racine) et `VERSION` dans `app/mind/config.py`.
3. `./build.sh`, valider, pousser.
4. Sur un serveur existant : relancer le nouveau `mind-install.sh`.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `app/mind/server.py` | outils MCP, consignes transmises à l'assistant, tâches de fond |
| `app/mind/oauth.py` | serveur d'autorisation OAuth 2.1, page de connexion |
| `app/mind/vault.py` | lecture et écriture dans le coffre, règles de sécurité des chemins |
| `app/mind/links.py` | liens, rétroliens, contrôle des projets, réparation au déplacement |
| `app/mind/index.py`, `decoupe.py` | découpage des notes, vecteurs Granite (ONNX), BM25, fusion |
| `deploy/installer.sh` | les 8 étapes d'installation, modes `serveur` et `docker` |
| `deploy/mind` | la commande d'administration |
| `outils_build.py` | retire les commentaires du paquet embarqué en vérifiant que le programme reste identique |
