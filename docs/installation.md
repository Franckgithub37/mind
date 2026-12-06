# Installer MIND, étape par étape

Deux situations :

- **Vous n'avez pas de serveur** : suivez cette page (serveur neuf, 20 à 30 minutes dont 10 d'attente).
- **Vous avez déjà un serveur avec Docker** : voir [docker-existant.md](docker-existant.md), puis reprenez ici à l'étape 5.

Avec Claude, le skill `mind-installation` déroule ces mêmes étapes en les expliquant une par une.

## Étape 1 - Ce qu'il faut

- Un compte chez un hébergeur de serveurs. Exemple documenté ici : Hostinger, offre **KVM 2** (2 processeurs, 8 Go de mémoire), de l'ordre de 9 à 22 euros par mois selon la durée d'engagement (prix à lire sur le site le jour de la commande).
- Un compte Claude ou ChatGPT.
- Un gestionnaire de mots de passe.

## Étape 2 - Créer le serveur

Dans hPanel : VPS > choisir **KVM 2** > système **Ubuntu 24.04** (version simple, sans panneau de contrôle) > centre de données proche de vous > définir un mot de passe root et le ranger dans le gestionnaire.

Notez le nom du serveur (du type `srv123456.hstgr.cloud`) : il servira d'adresse à MIND.

Si votre assistant dispose du connecteur Hostinger, il peut créer le serveur lui-même, après votre accord explicite sur le prix, et lancer l'installation tout seul (voir "Installation automatique" plus bas).

## Étape 3 - Lancer l'installateur

Ouvrez le terminal du serveur (hPanel > VPS > votre serveur > **Terminal**) et collez ces deux lignes :

```bash
curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o mind-install.sh
bash mind-install.sh
```

Le script ne pose aucune question. Il affiche huit étapes :

| # | Étape | Ce qu'elle fait |
|---|---|---|
| 1 | Vérifications | mémoire, disque, et s'assure que le serveur n'héberge pas déjà autre chose |
| 2 | Logiciels du système | Docker et quelques outils |
| 3 | Fichiers de MIND | dépose MIND dans `/opt/mind`, avec un coffre à la structure générique |
| 4 | Adresse publique | trouve le nom du serveur (`mind.srvNNN.hstgr.cloud`) |
| 5 | Mot de passe | le fabrique sur le serveur ; seule son empreinte est gardée dans la configuration |
| 6 | Protection du serveur | pare-feu, blocage des tentatives de connexion, mises à jour de sécurité automatiques |
| 7 | Construction et démarrage | lance MIND et le frontal HTTPS (certificat automatique) |
| 8 | Historique, sauvegardes, contrôle | historique toutes les 5 minutes, sauvegarde nocturne, vérification finale |

Durée : 5 à 10 minutes. Il se termine par un cadre "MIND est installé et répond". En cas d'"ÉCHEC", rien n'est perdu : relancez la même commande, il reprend sans rien effacer.

## Étape 4 - Contrôler

```bash
mind diagnostic
```

Attendu : "tout fonctionne". La ligne "recherche en mode mots exacts pour l'instant" est normale pendant 2 à 5 minutes : le modèle Granite se télécharge, MIND fonctionne déjà.

## Étape 5 - Récupérer l'adresse et le mot de passe

```bash
mind acces
```

Copiez l'adresse du connecteur (`https://.../mcp`) et le mot de passe dans votre gestionnaire. **Ne collez jamais le mot de passe dans une conversation avec un assistant.** Une fois noté :

```bash
mind acces --effacer
```

## Étape 6 - Brancher l'assistant

**Claude** : réglages des connecteurs (Personnaliser > Connecteurs, ou Paramètres > Connecteurs) > "Ajouter un connecteur personnalisé" > nom `MIND`, adresse `https://.../mcp`, champs avancés vides > "Connecter" > la page MIND s'ouvre, saisir le mot de passe.

**ChatGPT** : Paramètres > Connecteurs (ou Applications) > Paramètres avancés > activer le mode développeur > créer un connecteur, nom `MIND`, adresse `https://.../mcp`, authentification OAuth. Selon l'offre, l'écriture peut être limitée.

Le même MIND se branche sur autant de comptes et d'assistants que vous voulez.

## Étape 7 - L'instruction personnelle

À coller une fois dans les instructions personnelles de l'assistant, pour qu'il pense à MIND de lui-même :

> J'ai un second cerveau appelé MIND, branché en connecteur. Avant de répondre à une question qui touche à mes projets, mes contacts, mes décisions ou mes notes, cherche d'abord dans MIND. Quand je dis "note", "retiens" ou "range", écris-le dans MIND au bon endroit et dis-moi où. Ne me redemande pas ce que MIND contient déjà.

## Étape 8 - Première utilisation

Dans une **nouvelle conversation** :

1. "Personnalise mon second cerveau." L'assistant pose trois questions et adapte les dossiers.
2. "Note dans MIND que j'ai choisi tel prestataire pour tel projet, livraison en mars."
3. "Qu'est-ce qu'on a retenu pour ce projet ?" (avec d'autres mots : c'est la recherche par le sens).
4. "Montre-moi tout ce qui est relié à ce projet."

## Étape 9 - Les trois gestes de sécurité

1. Activer les sauvegardes automatiques de l'hébergeur et prendre un instantané.
2. Ajouter une clé SSH dans hPanel puis relancer `bash mind-install.sh` : la connexion SSH par mot de passe est alors coupée.
3. Activer la double authentification sur le compte de l'hébergeur et sur celui de l'assistant.

La liste complète : [securite.md](securite.md).

## Installation automatique (Hostinger, par l'assistant)

Hostinger permet d'attacher à un serveur un script lancé à sa création. Ce script ne se crée que par l'API, donc par un assistant muni du connecteur Hostinger. Son contenu tient en trois lignes :

```bash
#!/bin/bash
curl -fsSL https://raw.githubusercontent.com/Franckgithub37/mind/main/mind-install.sh -o /root/mind-install.sh
bash /root/mind-install.sh
```

L'assistant crée ce script, l'attache à la commande du serveur (après votre accord sur le prix), puis surveille `https://mind.srvNNN.hstgr.cloud/health`. Le journal de l'installation est dans `/post_install.log` et `/var/log/mind-install.log`. Il ne reste qu'à ouvrir le terminal pour `mind acces` : le mot de passe ne passe jamais par l'assistant.

## Sans accès à GitHub depuis le serveur

Téléchargez `mind-install.sh` sur votre ordinateur, puis :

```bash
scp mind-install.sh root@NOM-DU-SERVEUR:/root/
ssh root@NOM-DU-SERVEUR bash /root/mind-install.sh
```

## Mettre à jour, désinstaller

- **Mettre à jour** : relancer les deux lignes de l'étape 3. Notes, mot de passe et réglages sont conservés.
- **Désinstaller** : `cd /opt/mind && docker compose down`, récupérer `/opt/mind/coffre` et `/opt/mind/sauvegardes`, puis supprimer `/opt/mind`, `/etc/cron.d/mind` et `/usr/local/bin/mind`.
