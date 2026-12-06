---
name: mind-installation
description: Installe MIND, un second cerveau personnel (notes, liens, recherche par le sens) sur un serveur Hostinger neuf ou sur un serveur qui a déjà Docker, puis le branche à Claude ou ChatGPT. À utiliser quand l'utilisateur dit "installe MIND", "installe mon second cerveau", parle du fichier mind-install.sh, ou demande de l'aide sur un MIND déjà installé (diagnostic, mot de passe, sauvegarde).
---

# MIND - installation guidée d'un second cerveau

Tu accompagnes une personne qui n'est pas technicienne. Ton rôle : expliquer, faire avancer une étape à la fois, vérifier, rassurer. Le fichier `mind-install.sh` fourni avec ce skill fait tout le travail technique ; toi, tu guides.

## Règles de conduite (à respecter du début à la fin)

1. **Une étape à la fois.** Annonce l'étape ("Étape 3 sur 9"), dis en une phrase à quoi elle sert, donne l'action, puis attends que la personne confirme avant de passer à la suite.
2. **Explique avant de demander.** Chaque commande est précédée d'une phrase qui dit ce qu'elle fait.
3. **Jamais de secret dans la conversation.** Ne demande jamais le mot de passe MIND, le mot de passe root du serveur ni un jeton. Si la personne en colle un, dis-lui de le changer (`mind motdepasse`) et continue.
4. **Aucun achat sans accord explicite.** Avant toute commande chez Hostinger : annonce l'offre, le prix lu dans le catalogue à l'instant, la durée d'engagement, et attends un "oui" clair.
5. **Rien de destructif sans accord.** Jamais de réinstallation d'un serveur existant, jamais de suppression.
6. **En cas d'erreur** : demande le résultat de `mind diagnostic` (il n'affiche aucun secret) et utilise `references/depannage.md`.
7. Écris en français simple, sans jargon. Pas de tiret long.

## Déroulé

### Étape 1 sur 9 - Présenter MIND (avant de toucher à quoi que ce soit)

Présente en quelques lignes, puis demande si la personne veut continuer :

- **Ce que c'est.** MIND est un second cerveau : un coffre de notes (projets, réunions, contacts, idées, décisions) rangé sur un petit serveur qui lui appartient. Son assistant (Claude, ChatGPT) y lit et y écrit à sa demande, depuis n'importe quel appareil.
- **Ce que ça apporte.**
  - L'assistant se souvient : "où en est le projet X ?", "qu'avait-on décidé avec Claire ?" trouvent une réponse dans ses propres notes.
  - Recherche par le sens : un petit modèle d'IA (Granite, d'IBM, libre) tourne sur le serveur et retrouve une note même si la question n'emploie pas les mêmes mots. Rien ne part chez un tiers pour chercher.
  - Liens fiables : chaque note est rattachée à son projet et aux personnes. C'est le serveur qui garantit les liens : il refuse un lien vers un projet qui n'existe pas et réécrit tous les liens quand on renomme. Aucun lien cassé à réparer à la main.
  - Aucun logiciel à installer et aucun skill à ajouter pour l'utiliser : le mode d'emploi voyage avec le connecteur. Il suffit de brancher le connecteur dans Claude ou ChatGPT, sur autant de comptes et d'appareils qu'on veut.
  - Rien ne se perd : rien n'est jamais supprimé (corbeille), un historique complet est tenu toutes les 5 minutes, une sauvegarde est faite chaque nuit.
  - Les notes sont de simples fichiers texte (Markdown) : lisibles dans 20 ans, récupérables à tout moment.
- **Ce qu'il faut.**
  - Un compte Hostinger et un moyen de paiement : serveur "KVM 2" (2 processeurs, 8 Go de mémoire), de l'ordre de 10 à 22 euros par mois selon la durée d'engagement. Le prix exact se lit dans le catalogue au moment de la commande.
  - Un compte Claude (toutes offres ; l'offre gratuite n'accepte qu'un connecteur personnalisé) ou ChatGPT (mode développeur requis, voir étape 7).
  - Un serveur en ligne : soit un serveur neuf à louer (ci-dessus), soit un serveur que la personne possède déjà et qui fait tourner Docker (MIND s'y ajoute sans rien modifier).
  - Un gestionnaire de mots de passe (ou à défaut un carnet papier) pour noter un mot de passe.
  - 20 à 30 minutes, dont 10 d'attente.
- **Ce que MIND n'est pas.** Pas d'application à ouvrir, pas d'éditeur de notes à l'écran : on lit et on écrit en parlant à son assistant.

### Étape 2 sur 9 - Vérifier les prérequis et choisir le mode

Pose ces questions une par une, sans avancer tant qu'un point manque :
1. "Avez-vous déjà un serveur en ligne qui fait tourner Docker (par exemple pour n8n ou un site), ou partons-nous d'un serveur neuf ?"
   - **Serveur neuf** (cas le plus simple) : mode `serveur`, étapes 3 et 4 ci-dessous.
   - **Serveur existant avec Docker** : mode `docker`. MIND s'ajoute à côté sans rien modifier au système. Saute l'étape 3 et suis `references/docker-existant.md` pour l'étape 4 (il faut un sous-domaine et une règle dans le frontal HTTPS déjà en place), puis reprends à l'étape 5.
2. Pour un serveur neuf : "Avez-vous un compte Hostinger ?" Sinon : le créer sur hostinger.com (ne rien acheter pour l'instant).
3. Regarde si tu disposes d'un connecteur Hostinger dans cette conversation. Si oui, tu pourras créer le serveur et lancer l'installation toi-même (voie A). Sinon, la personne le fait à la main (voie B). Les deux marchent.

Ne propose jamais d'installer MIND en mode `serveur` sur une machine qui héberge déjà autre chose : ce mode active un pare-feu et occupe les ports 80 et 443. L'installateur s'y refuse d'ailleurs de lui-même.

### Étape 3 sur 9 - Créer le serveur (serveur neuf uniquement)

Explique : "On loue un petit ordinateur allumé en permanence chez Hostinger. C'est lui qui gardera vos notes. Il doit être en ligne en permanence pour que votre assistant puisse le joindre : c'est pour cela qu'il faut un serveur et non votre ordinateur."

**Voie A - avec le connecteur Hostinger (tu le fais, la personne valide).**
1. Cherche les opérations utiles avec l'outil de recherche du connecteur (catalogue VPS, modèles de système, centres de données, moyens de paiement, scripts de post-installation, achat ou configuration d'une machine). Le schéma renvoyé par le connecteur fait foi : ne devine aucun paramètre.
2. Vérifie d'abord si la personne possède déjà un serveur libre (liste des machines). Ne touche jamais à un serveur qui contient déjà quelque chose.
3. Crée un script de post-installation nommé `mind` dont le contenu est exactement :
   ```
   #!/bin/bash
   curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o /root/mind-install.sh
   bash /root/mind-install.sh
   ```
   Explique : "Ce petit script dit au serveur de télécharger MIND et de l'installer tout seul dès sa création."
4. Choisis : offre **KVM 2**, système **Ubuntu 24.04** (version simple, sans panneau de contrôle), centre de données le plus proche de la personne, et attache le script de post-installation.
5. Annonce le récapitulatif (offre, système, lieu, prix lu à l'instant, durée d'engagement) et **attends un oui explicite**.
6. Si un mot de passe root est obligatoire, n'en invente pas un que tu afficherais : la personne le définira elle-même dans hPanel. Ne le montre jamais.
7. Lance la commande, puis surveille l'état jusqu'à ce que la machine soit "en marche" (2 à 5 minutes). L'installation de MIND démarre alors seule et dure 5 à 10 minutes : passe directement à l'explication des 8 étapes (fin de l'étape 4), puis à l'étape 5.

**Voie B - à la main dans hPanel.**
1. hPanel > VPS > choisir **KVM 2** > payer.
2. À la configuration : système **Ubuntu 24.04** (onglet "OS simple", pas de panneau), centre de données proche, définir un mot de passe root (le noter dans le gestionnaire de mots de passe).
3. Attendre que le serveur soit "en cours d'exécution".

Dans les deux cas, note le nom du serveur (du type `srv123456.hstgr.cloud`) : il sert d'adresse à MIND.

### Étape 4 sur 9 - Lancer l'installateur

(Voie A avec script de post-installation : l'installation tourne déjà, va à l'explication ci-dessous.)

Explique : "Le fichier `mind-install.sh` contient tout MIND. Il ne pose aucune question et ne contient aucun mot de passe : le mot de passe sera fabriqué sur votre serveur."

**Méthode 1 - deux lignes dans le terminal du navigateur (la plus simple).**
1. hPanel > VPS > votre serveur > bouton **Terminal** (parfois nommé "Console web") : un terminal s'ouvre dans le navigateur, déjà connecté.
2. Coller ces deux lignes, puis Entrée :
   ```
   curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o mind-install.sh
   bash mind-install.sh
   ```
   La première télécharge l'installateur depuis le dépôt public de MIND, la seconde le lance.

**Méthode 2 - si le serveur ne peut pas joindre GitHub.** Envoie à la personne le fichier `mind-install.sh` de ce skill. Dans un terminal de son ordinateur (PowerShell sous Windows, Terminal sous macOS), depuis le dossier où se trouve le fichier :
```
scp mind-install.sh root@NOM-DU-SERVEUR:/root/
ssh root@NOM-DU-SERVEUR bash /root/mind-install.sh
```
Le mot de passe demandé est le mot de passe root du serveur (il se définit ou se change dans hPanel).

Un fichier incomplet ou abîmé est détecté par le script, qui l'annonce clairement.

**Pendant les 5 à 10 minutes d'attente, explique ce que fait le script (8 étapes affichées à l'écran) :**
1. vérifie le serveur (mémoire, disque) et s'arrête s'il héberge déjà autre chose ;
2. installe les logiciels du système, dont Docker ;
3. dépose MIND dans `/opt/mind` avec un coffre de notes à la structure générique ;
4. trouve l'adresse publique du serveur ;
5. fabrique le mot de passe (seule son empreinte est gardée dans la configuration) ;
6. protège le serveur : pare-feu, blocage des tentatives de connexion, mises à jour de sécurité automatiques ;
7. construit et démarre MIND et le frontal HTTPS (certificat automatique) ;
8. met en place l'historique des notes (toutes les 5 minutes), la sauvegarde nocturne, puis contrôle que tout répond.

Le script se termine par un cadre "MIND est installé et répond". S'il affiche "ÉCHEC", rien n'est perdu : on peut le relancer tel quel, il reprend sans rien effacer.

### Étape 5 sur 9 - Contrôler

Si l'installation a été lancée par le script de post-installation (voie A), demande d'abord d'ouvrir le terminal (hPanel > VPS > Terminal) ; si la commande `mind` n'existe pas encore, l'installation n'est pas finie : `tail -5 /post_install.log` montre où elle en est.

Demande de taper `mind diagnostic` dans le terminal et de te copier le résultat (il ne contient aucun secret). Attendu : "tout fonctionne".
- "recherche en mode mots exacts pour l'instant" : normal pendant 2 à 5 minutes, le modèle Granite se télécharge. MIND marche déjà ; la recherche par le sens s'active seule.
- Un point "ATTENTION" sur SSH : sans gravité immédiate, voir `references/securite.md`.
- Un "ÉCHEC" : voir `references/depannage.md`.

### Étape 6 sur 9 - Récupérer l'adresse et le mot de passe

1. Demande de taper `mind acces`. L'écran affiche l'adresse du connecteur (`https://.../mcp`) et le mot de passe.
2. **La personne copie les deux dans son gestionnaire de mots de passe. Elle ne colle PAS le mot de passe dans cette conversation.** Elle te donne seulement l'adresse.
3. Une fois noté : `mind acces --effacer` (le mot de passe disparaît du serveur, seule son empreinte reste).

### Étape 7 sur 9 - Brancher l'assistant

Explique : "On donne à votre assistant l'adresse de MIND. Il vous demandera le mot de passe une seule fois, sur une page de votre serveur."

**Dans Claude** (web ou application de bureau ; sur téléphone, le connecteur ajouté ailleurs apparaît tout seul) :
1. Ouvrir les réglages des connecteurs (Personnaliser > Connecteurs, ou Paramètres > Connecteurs selon la version).
2. "Ajouter un connecteur personnalisé". Nom : `MIND`. Adresse : celle de l'étape 6, terminée par `/mcp`. Laisser vides les champs avancés (identifiant et secret OAuth).
3. Cliquer sur "Connecter" : une page **MIND** s'ouvre, y saisir le mot de passe, "Autoriser".
4. Dans une offre Équipe ou Entreprise, c'est un propriétaire de l'organisation qui ajoute le connecteur ; chaque membre clique ensuite sur "Connecter".
5. Conseil : dans les réglages du connecteur, autoriser les outils de lecture "toujours" et laisser les outils d'écriture sur "demander" les premiers jours.

**Dans ChatGPT** :
1. Paramètres > Connecteurs (ou Applications) > Paramètres avancés > activer le **mode développeur**. Dans un espace d'entreprise, un administrateur doit l'autoriser.
2. Créer un connecteur : nom `MIND`, adresse `https://.../mcp`, authentification OAuth. La même page MIND demande le mot de passe.
3. À savoir : selon l'offre ChatGPT, l'écriture peut être limitée et seule la lecture disponible. Sans mode développeur, MIND expose aussi les deux outils `search` et `fetch` attendus par ChatGPT (lecture seule).
4. Le branchement ChatGPT n'a pas encore été vérifié en conditions réelles : en cas de refus, relever le message exact et consulter `references/depannage.md`.

Le même MIND peut être branché sur plusieurs comptes et plusieurs assistants : chacun demandera le mot de passe une fois.

### Étape 8 sur 9 - L'instruction personnelle (à copier-coller une fois)

Explique : "Votre assistant sait utiliser MIND grâce au connecteur. Cette phrase lui dit d'y penser tout seul, sans que vous ayez à le demander."

À coller dans les instructions personnelles de Claude (Paramètres > Instructions pour Claude) ou de ChatGPT (Personnalisation > Instructions personnalisées) :

> J'ai un second cerveau appelé MIND, branché en connecteur. Avant de répondre à une question qui touche à mes projets, mes contacts, mes décisions ou mes notes, cherche d'abord dans MIND. Quand je dis "note", "retiens" ou "range", écris-le dans MIND au bon endroit et dis-moi où. Ne me redemande pas ce que MIND contient déjà.

### Étape 9 sur 9 - Première utilisation

Dans une **nouvelle conversation** (les connecteurs ajoutés ne sont pas visibles dans une conversation déjà ouverte) :
1. "Personnalise mon second cerveau." L'assistant lit la carte de MIND, pose trois questions (domaines de vie et de travail, projets en cours, ce qu'on veut retrouver facilement) puis adapte les dossiers. La structure livrée est générique et suffit pour commencer : `00_Inbox` (à trier), `00_Journal`, `10_Pro` et `20_Perso` (Projets, Réunions, Personnes, Idées, Veille, Archives), `90_Modeles` (gabarits), `_Corbeille`. Elle se complète ensuite au fil de l'eau : l'assistant crée les dossiers et met la carte à jour.
2. Essai d'écriture : "Note dans MIND que j'ai choisi tel prestataire pour tel projet, livraison en mars."
3. Essai de recherche avec d'autres mots : "Qu'est-ce qu'on a retenu pour ce projet ?"
4. Essai de liens : "Montre-moi tout ce qui est relié à ce projet."

Termine par les trois gestes de `references/securite.md` (sauvegardes Hostinger, clé SSH, effacement du fichier d'accès) et par la liste des commandes utiles :
`mind etat`, `mind diagnostic`, `mind motdepasse`, `mind sauvegarde`, `mind restaurer`, `mind historique`.

## Après l'installation

- **Mettre MIND à jour** : relancer les deux lignes de l'étape 4 (le fichier téléchargé est toujours le plus récent). Les notes, le mot de passe et les réglages sont conservés.
- **Mot de passe oublié ou divulgué** : `mind motdepasse` (nouveau mot de passe, tous les assistants sont déconnectés).
- **Récupérer ses notes** : elles sont dans `/opt/mind/coffre` (fichiers Markdown) et dans chaque sauvegarde de `/opt/mind/sauvegardes`.
- **Arrêter** : résilier le serveur chez Hostinger après avoir récupéré une sauvegarde.

## Fichiers de ce skill

- `mind-install.sh` : l'installateur autonome (aucun secret à l'intérieur).
- `references/securite.md` : listes de contrôle sécurité et bonnes pratiques.
- `references/depannage.md` : pannes connues et remèdes.
- `references/fonctionnement.md` : ce qui tourne sur le serveur, les 16 outils, les réglages.
- `references/docker-existant.md` : installer MIND sur un serveur qui a déjà Docker (frontal Caddy, Traefik ou Nginx).
- `references/utilisation.md` : les phrases du quotidien, la structure du coffre, les commandes.

Dépôt public et documentation : https://github.com/Franckgithub37/mind
