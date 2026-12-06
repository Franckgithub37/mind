# MIND - fonctionnement

## Ce qui tourne sur le serveur

```
Internet (HTTPS 443)
      |
   Caddy  : certificat automatique, en-têtes de sécurité, limite de taille
      |
   MIND   : serveur MCP + connexion OAuth + coffre + liens + recherche (un seul programme Python, sans privilège)
      |
  /opt/mind/coffre      vos notes, en fichiers Markdown
  /opt/mind/data        index de recherche (SQLite), modèle Granite, connexions, journaux
  /opt/mind/historique.git   historique de toutes les versions des notes (hors de portée du service)
  /opt/mind/sauvegardes      une archive vérifiée par nuit, 14 jours
```

Pas de base de données à administrer, pas de service tiers : deux conteneurs Docker, environ 600 Mo de mémoire. En mode `docker` (serveur qui a déjà Docker), Caddy n'est pas lancé : MIND écoute sur `127.0.0.1:8100` et c'est le frontal déjà en place qui lui transmet les requêtes.

## Recherche par le sens

- Modèle : `ibm-granite/granite-embedding-97m-multilingual-r2` (IBM, licence Apache 2.0, multilingue), exécuté sur le serveur avec ONNX Runtime. Aucune note n'est envoyée à un service extérieur pour être indexée.
- Chaque note est découpée par titres ; chaque extrait reçoit un vecteur de 384 nombres qui représente son sens.
- Une question est transformée de la même façon ; MIND combine la proximité de sens et la recherche par mots exacts (BM25), puis fusionne les deux classements.
- Mise à jour incrémentale : 15 secondes après chaque écriture, et un contrôle toutes les 2 heures. Seules les notes modifiées sont recalculées.
- Si le modèle n'est pas disponible (premier démarrage, panne réseau), MIND continue en mots exacts et rattrape les vecteurs dès que possible.
- Ordres de grandeur mesurés sur 2 processeurs : une recherche en 0,03 seconde sur 1 200 extraits ; indexation d'environ 8 extraits longs par seconde.

## Liens garantis par le serveur

- `projet: "[[X]]"` est refusé si la fiche X n'existe pas ; le refus liste les fiches existantes.
- Le nom d'une fiche projet est unique dans tout le coffre.
- Renommer ou déplacer une note ou un dossier réécrit tous les liens qui y mènent.
- `mind_liens` donne tout ce qui pointe vers une note ; `mind_verifier` liste les liens morts et les doublons.

## Les 16 outils du connecteur

Lecture : `mind_carte`, `mind_chercher` (sens), `mind_chercher_texte` (mot exact), `mind_lister`, `mind_lire`, `mind_liens`, `mind_verifier`, `mind_etat`, plus `search` et `fetch` (format attendu par ChatGPT).
Écriture : `mind_ecrire`, `mind_modifier`, `mind_creer_dossier`, `mind_deplacer`, `mind_corbeille`, `mind_reindexer`.

Le mode d'emploi (quand chercher, comment classer, règles de liens, première personnalisation) est transmis à l'assistant par le connecteur lui-même : c'est ce qui remplace un skill côté utilisateur.

## Réglages (fichier /opt/mind/.env, puis `mind redemarrer`)

| Clé | Rôle | Valeur par défaut |
|---|---|---|
| `MIND_DOMAIN`, `PUBLIC_URL` | adresse publique | trouvée à l'installation |
| `TZ` | fuseau horaire des dates | celui du serveur, ou Europe/Paris |
| `INDEX_INTERVAL_MIN` | contrôle périodique de l'index | 120 |
| `EMBED_THREADS` | processeurs utilisés par le modèle | nombre de coeurs (4 au plus) |
| `CHATGPT_COMPAT` | outils `search` et `fetch` | 1 (0 pour les masquer) |
| `ALLOWED_REDIRECT_PREFIXES` | assistants autorisés à se connecter | Claude et ChatGPT |
| `MIND_RETENTION_JOURS` | durée de conservation des sauvegardes | 14 |
| `MIND_MEM` | plafond de mémoire du conteneur | 60 % de la mémoire, 6 Go au plus |
| `MIND_MODE`, `MIND_FRONTAL`, `MIND_PORT`, `MIND_RESEAU`, `MIND_TRAEFIK` | mode d'installation et frontal : se règlent en relançant l'installateur (voir docker-existant.md) | `serveur`, `caddy` |
