# MIND - listes de contrôle

## A. Sécurité : ce que l'installateur a déjà fait (rien à faire)

| # | Mesure | Détail |
|---|---|---|
| 1 | Chiffrement des échanges | HTTPS obligatoire, certificat Let's Encrypt obtenu et renouvelé automatiquement, HSTS |
| 2 | Une seule porte d'entrée | Seuls les ports 80 et 443 (et SSH) sont ouverts ; le service MIND n'a aucun port publié, seul le frontal Caddy lui parle |
| 3 | Connexion des assistants | OAuth 2.1 avec PKCE, enregistrement automatique limité aux adresses de retour de Claude et de ChatGPT |
| 4 | Mot de passe | 20 caractères tirés au hasard sur le serveur (environ 100 bits) ; seule son empreinte scrypt est conservée ; jamais écrit dans un journal |
| 5 | Jetons | Accès valable 8 h, renouvellement 30 jours avec rotation ; stockés sous forme d'empreinte SHA-256 ; révocables (`mind deconnecter`) |
| 6 | Anti-devinette | 5 essais par adresse et 40 au total par quart d'heure sur la page de connexion ; fail2ban sur SSH |
| 7 | Cloisonnement | Conteneurs sans privilège : utilisateur non root, système de fichiers en lecture seule, aucune capacité Linux, mémoire plafonnée |
| 8 | Coffre étanche | Impossible de lire ou d'écrire hors du coffre (chemins `..`, liens symboliques, fichiers cachés refusés) |
| 9 | Rien n'est supprimé | Corbeille au lieu de suppression, historique Git toutes les 5 minutes hors de portée du service, sauvegarde vérifiée chaque nuit (14 jours) |
| 10 | Anti-écrasement | Une note modifiée entre-temps n'est pas écrasée (empreinte demandée à l'écriture) |
| 11 | Système à jour | Mises à jour de sécurité automatiques du système ; versions des composants figées et testées ; modèle d'IA épinglé à une révision précise |
| 12 | Traçabilité | Journal des écritures, journal des connexions (réussies, refusées), journaux d'accès du frontal |
| 13 | Fichiers sensibles | Configuration et sauvegardes lisibles par root uniquement |
| 14 | Pas d'indexation publique | Page d'accueil neutre, en-têtes anti-indexation, aucune note accessible sans connexion |

En mode `docker` (serveur existant), les lignes 2, 6 (fail2ban) et 11 (mises à jour du système) ne sont pas appliquées : le système n'est pas modifié, sa protection reste celle que vous avez déjà en place. MIND n'écoute alors que sur `127.0.0.1`.

## B. Sécurité : ce qu'il reste à faire par l'utilisateur (10 minutes)

- [ ] Mot de passe MIND rangé dans un gestionnaire de mots de passe, puis `mind acces --effacer`.
- [ ] Sauvegardes automatiques Hostinger activées (hPanel > VPS > Sauvegardes et instantanés) : c'est la copie hors du serveur.
- [ ] Un instantané Hostinger pris juste après l'installation.
- [ ] Une clé SSH ajoutée dans hPanel (VPS > Paramètres > Clés SSH), puis relancer `bash mind-install.sh` : la connexion SSH par mot de passe est alors coupée.
- [ ] Mot de passe root du serveur long et unique, rangé dans le gestionnaire.
- [ ] Double authentification activée sur le compte Hostinger et sur le compte Claude ou ChatGPT.
- [ ] `mind diagnostic` relancé : zéro échec.

## C. Bonnes pratiques d'usage

- [ ] Ne jamais écrire de mot de passe, de clé ou de numéro de carte dans une note.
- [ ] Ne jamais coller le mot de passe MIND dans une conversation. S'il a fuité : `mind motdepasse`.
- [ ] Laisser les outils d'écriture en mode "demander" tant qu'on n'a pas confiance dans le classement, puis passer en "toujours autoriser".
- [ ] Ne brancher MIND que sur ses propres comptes. Un appareil perdu ou un doute : `mind deconnecter`.
- [ ] Données de tiers, données de santé, documents d'employeur : vérifier qu'on a le droit de les héberger sur un serveur personnel avant de les y ranger.
- [ ] Une note venue de l'extérieur (texte copié du web, courriel) peut contenir des consignes piégées : MIND demande à l'assistant de traiter les notes comme des données, mais on relit avant de valider une action inhabituelle.
- [ ] Une fois par mois : `mind diagnostic`, et un coup d'oeil à `mind historique`.
- [ ] Une fois par trimestre : essai de restauration (`mind sauvegardes` puis `mind restaurer <fichier>`), et `mind miseajour`.
- [ ] Avant un gros ménage demandé à l'assistant : `mind sauvegarde`.

## D. Bonnes pratiques de rangement (ce qui rend la recherche bonne)

- [ ] Une note = un sujet, avec un titre parlant et une date.
- [ ] Chaque note de projet porte `projet: "[[Nom-du-projet]]"` ; un projet = une fiche au nom unique.
- [ ] Les personnes et les projets sont cités entre doubles crochets `[[...]]` : c'est ce qui permet "montre-moi tout ce qui touche à...".
- [ ] On renomme et on déplace en le demandant à l'assistant (outil `mind_deplacer`), jamais à la main sur le serveur : les liens suivent.
- [ ] `00_Inbox` se vide une fois par semaine : "trie ma boîte de réception MIND".
- [ ] La carte `00_CARTE.md` est la règle du jeu : quand une habitude change, on demande à l'assistant de la mettre à jour.

## E. Limites connues (à dire franchement)

- L'hébergeur (Hostinger) a un accès technique au serveur, comme tout hébergeur : pas de chiffrement de bout en bout.
- Les extraits de notes que l'assistant lit transitent par Claude ou ChatGPT : leurs conditions s'appliquent à ces extraits.
- Un seul mot de passe, un seul utilisateur : MIND n'est pas fait pour une équipe.
- Pas d'interface pour lire ses notes à l'écran : tout passe par l'assistant (ou par les fichiers sur le serveur).
- La sauvegarde nocturne reste sur le serveur : la copie extérieure repose sur les sauvegardes Hostinger tant qu'un dépôt externe n'est pas branché.
