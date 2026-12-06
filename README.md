# MIND

**Un second cerveau personnel, sur votre serveur, branché à Claude ou à ChatGPT.**

MIND range ce que vous dites à votre assistant (notes, projets, réunions, contacts, décisions), le relie, et le retrouve par le sens. Les notes sont de simples fichiers Markdown rangés dans un coffre sur un serveur qui vous appartient. L'assistant y lit et y écrit à travers un connecteur MCP protégé par mot de passe. La recherche comprend les reformulations grâce à un petit modèle d'IA libre, Granite d'IBM, qui tourne sur le serveur lui-même : aucune note ne part chez un tiers pour être indexée. Les liens entre notes, projets et personnes sont garantis par le serveur (il refuse un lien vers un projet qui n'existe pas et réécrit les liens quand on renomme). Rien n'est jamais supprimé : corbeille, historique de toutes les versions toutes les 5 minutes, sauvegarde chaque nuit. Il n'y a ni application à installer ni skill à ajouter pour s'en servir : le mode d'emploi voyage avec le connecteur. MIND s'installe en dix minutes avec un seul fichier, soit sur un petit serveur neuf (par exemple une VM Hostinger KVM 2), soit à côté de vos services sur un serveur qui fait déjà tourner Docker.

Version 1.1.0 - [page d'installation](docs/installation.md) - [Docker existant](docs/docker-existant.md) - [utilisation](docs/utilisation.md) - [fonctionnement](docs/fonctionnement.md) - [sécurité](docs/securite.md) - [dépannage](docs/depannage.md) - [présentation et suivi d'installation (PowerPoint)](docs/MIND-presentation-et-suivi-installation.pptx)

## Ce que fait MIND

| Fonction | En clair |
|---|---|
| Mémoire de l'assistant | "Où en est le projet X ?", "Qu'avait-on décidé avec Claire ?" trouvent une réponse dans vos propres notes |
| Recherche par le sens | Modèle Granite 97M multilingue exécuté sur le serveur, combiné à la recherche par mots exacts ; 0,03 s sur 1 200 extraits |
| Liens garantis | `projet: "[[X]]"` refusé si la fiche X n'existe pas, nom de fiche projet unique, liens réécrits au renommage, contrôle des liens morts |
| Mode d'emploi embarqué | Les consignes (quand chercher, où classer, comment relier) sont transmises par le connecteur : rien à installer côté assistant |
| Multi-assistants | Protocole MCP + OAuth 2.1 : Claude, ChatGPT, plusieurs comptes, tous vos appareils |
| Structure prête puis personnalisée | Coffre générique à la livraison ; l'assistant propose de l'adapter en trois questions au premier échange |
| Rien ne se perd | Corbeille, historique Git toutes les 5 minutes, sauvegarde nocturne vérifiée (14 jours), restauration en une commande |
| Sécurité d'origine | HTTPS automatique, pare-feu, fail2ban, mises à jour automatiques, conteneurs sans privilège, mot de passe créé sur le serveur |
| Toujours disponible | Si le modèle manque, MIND cherche en mots exacts et rattrape seul les calculs |
| Auto-diagnostic | `mind diagnostic` côté serveur, outil `mind_etat` côté assistant, sans aucun secret affiché |

## Ce qu'il faut

- **Un serveur Linux avec une adresse publique.** MIND doit être joignable en HTTPS par votre assistant, 24 h sur 24 : c'est pour cela qu'il faut une machine en ligne (une VM), et non votre ordinateur. Deux possibilités :
  - un **serveur neuf** dédié : Ubuntu 24.04, 2 processeurs, 4 à 8 Go de mémoire (Hostinger KVM 2 ou équivalent) ;
  - un **serveur que vous avez déjà**, avec Docker et un frontal HTTPS (Caddy, Traefik, Nginx) : MIND s'ajoute à côté, sans rien modifier au système. Comptez environ 600 Mo de mémoire et 2 Go de disque.
- **Un assistant** : Claude (toutes offres ; l'offre gratuite n'accepte qu'un connecteur personnalisé) ou ChatGPT (mode développeur).
- **Un gestionnaire de mots de passe** pour ranger le mot de passe créé à l'installation.

## Installation rapide

**Serveur neuf** (en root, sur le serveur) :

```bash
curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o mind-install.sh
bash mind-install.sh
```

**Serveur qui a déjà Docker** (rien n'est modifié sur le système) :

```bash
curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o mind-install.sh
MIND_MODE=docker MIND_DOMAIN=mind.votre-domaine.fr bash mind-install.sh
```

Puis `mind diagnostic`, `mind acces`, et on branche le connecteur `https://votre-adresse/mcp` dans l'assistant. Le détail, étape par étape : [docs/installation.md](docs/installation.md). Avec Claude, le skill [`skill/mind-installation`](skill/mind-installation) guide toute l'installation.

Le script ne contient aucun secret et ne pose aucune question. Il est rejouable : relancé sur une installation existante, il met MIND à jour sans toucher aux notes ni au mot de passe. S'il détecte que le serveur héberge déjà des services, il s'arrête et propose le mode `docker` au lieu d'activer un pare-feu.

## Ce qui est en place

```
Assistant (Claude, ChatGPT)
      |  HTTPS + OAuth 2.1
Frontal HTTPS (Caddy fourni, ou le vôtre en mode docker)
      |
Service MIND : serveur MCP, connexion, coffre, liens, recherche  (un conteneur Python sans privilège)
      |
/opt/mind/coffre           vos notes en Markdown
/opt/mind/data             index de recherche (SQLite), modèle Granite, connexions, journaux
/opt/mind/historique.git   toutes les versions des notes, hors de portée du service
/opt/mind/sauvegardes      une archive vérifiée par nuit
```

- **Recherche** : `ibm-granite/granite-embedding-97m-multilingual-r2` (licence Apache 2.0), exécuté avec ONNX Runtime, sans PyTorch. Vecteurs stockés dans SQLite, fusion avec BM25. Mise à jour incrémentale 15 secondes après chaque écriture.
- **16 outils MCP** : `mind_carte`, `mind_chercher`, `mind_chercher_texte`, `mind_lister`, `mind_lire`, `mind_liens`, `mind_verifier`, `mind_etat`, `mind_ecrire`, `mind_modifier`, `mind_creer_dossier`, `mind_deplacer`, `mind_corbeille`, `mind_reindexer`, plus `search` et `fetch` au format attendu par ChatGPT.
- **Commande `mind`** sur le serveur : `etat`, `diagnostic`, `acces`, `motdepasse`, `deconnecter`, `sauvegarde`, `restaurer`, `historique`, `journaux`, `reindexer`, `miseajour`.

## État des vérifications

- Vérifié automatiquement : 76 contrôles (coffre, liens, index, OAuth, MCP de bout en bout), installation complète en environnement d'essai dans les deux modes, avec le vrai modèle Granite, derrière Caddy et derrière un frontal existant ; mise à jour, sauvegarde, restauration, changement de mot de passe.
- Reste à valider en conditions réelles : première installation sur une VM Hostinger neuve, branchement dans ChatGPT, étiquettes Traefik.

## Limites connues

- Pas d'écran pour lire ses notes : tout passe par l'assistant, ou par les fichiers du serveur.
- Un seul utilisateur, un seul mot de passe.
- L'hébergeur a un accès technique au serveur ; les extraits lus par l'assistant passent par Claude ou ChatGPT.
- La sauvegarde nocturne reste sur le serveur : prévoyez une copie extérieure (sauvegardes de l'hébergeur).

## Contenu du dépôt

| Chemin | Rôle |
|---|---|
| `mind-install.sh` | l'installateur autonome (fabriqué par `build.sh`) |
| `app/` | le service (Python) et son image Docker |
| `coffre/` | la structure générique livrée à l'installation |
| `deploy/` | composition Docker, Caddy, installateur en 8 étapes, commande `mind` |
| `docs/` | la documentation |
| `skill/mind-installation/` | le skill d'installation guidée pour Claude |
| `tests/` | les 76 vérifications |

Fabriquer et tester : voir [docs/developpement.md](docs/developpement.md).

## Licence

Non définie à ce stade : par défaut, tous droits réservés. Le modèle Granite est distribué par IBM sous licence Apache 2.0 et n'est pas inclus dans ce dépôt (il est téléchargé à l'installation).
