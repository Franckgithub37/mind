# MIND - dépannage

Toujours commencer par `mind diagnostic` (aucun secret affiché) et, si besoin, `mind journaux`.

| Symptôme | Cause probable | Remède |
|---|---|---|
| "Le fichier d'installation est incomplet ou abîmé" | Collage coupé dans le terminal | Recoller le fichier en entier, ou utiliser `scp` (étape 4, méthode 2) |
| L'installation s'arrête sur "ÉCHEC pendant : 2/8" | Le système faisait ses propres mises à jour au premier démarrage | Attendre 2 minutes et relancer `bash mind-install.sh` |
| "Aucun nom ne pointe vers ce serveur" | Le nom `mind.srvNNN.hstgr.cloud` n'est pas résolu | Relancer plus tard, ou créer un enregistrement DNS de type A vers l'adresse IP du serveur puis `MIND_DOMAIN=mon.nom bash mind-install.sh` |
| "ÉCHEC pendant : 7/8" | Téléchargement des images impossible | Relancer : le script bascule seul sur un miroir. Vérifier `df -h` (disque plein ?) |
| Diagnostic : "HTTPS injoignable ou certificat absent" | Certificat pas encore délivré, ou pare-feu Hostinger actif devant le serveur | Attendre 3 minutes. Dans hPanel > VPS > Pare-feu : autoriser 80 et 443 en TCP si un pare-feu géré est activé. Puis `mind journaux` |
| Diagnostic : "recherche en mode mots exacts" depuis plus de 15 minutes | Le modèle n'a pas pu être téléchargé (huggingface.co) | `mind journaux` ; nouvel essai automatique toutes les 10 minutes ; `mind redemarrer` pour forcer |
| Claude : "impossible de se connecter au connecteur" | Adresse sans `/mcp`, ou champs OAuth avancés remplis | Adresse exacte `https://.../mcp`, champs avancés vides |
| Page MIND : "Mot de passe incorrect" | Faute de frappe (les groupes sont séparés par des tirets) | Copier-coller depuis le gestionnaire. Perdu : `mind motdepasse` |
| Page MIND : "Trop de tentatives" | 5 essais ratés | Attendre 15 minutes |
| "Demande expirée" | Page de connexion ouverte depuis plus de 10 minutes | Relancer "Connecter" depuis l'assistant |
| L'assistant n'utilise pas MIND de lui-même | Instruction personnelle absente, ou conversation ouverte avant l'ajout du connecteur | Étape 8, puis nouvelle conversation. On peut toujours dire "cherche dans MIND" |
| L'assistant ne voit pas une note toute récente dans la recherche par le sens | Index mis à jour 15 secondes après l'écriture | Réessayer, ou demander "réindexe MIND" |
| Écriture refusée : "Projet inconnu" | La note cite un projet sans fiche | Comportement voulu : choisir une fiche proposée ou faire créer la fiche du projet |
| ChatGPT refuse le connecteur | Mode développeur inactif, ou offre sans connecteurs personnalisés | Activer le mode développeur ; relever le message exact |
| Tout redémarrer | | `mind redemarrer` ; en dernier recours redémarrer le serveur depuis hPanel (MIND repart seul) |
| Revenir en arrière après une erreur de rangement | | `mind historique`, `mind sauvegardes`, `mind restaurer <fichier> --oui` (l'état actuel est mis de côté, rien n'est effacé) |
| "Ce serveur héberge déjà des services" | L'installateur a vu des conteneurs ou les ports 80 et 443 occupés | Comportement voulu : relancer avec `MIND_MODE=docker MIND_DOMAIN=...` (voir docker-existant.md) |
| Mode docker : "ne répond pas : votre frontal HTTPS ne transmet pas encore" | La règle du frontal manque ou vise le mauvais port | Ajouter la règle `https://domaine -> 127.0.0.1:8100` (exemples dans docker-existant.md), recharger le frontal |
| Mode docker : "Démarrage impossible" | Port 8100 déjà pris, ou réseau Docker introuvable | `MIND_PORT=8101`, vérifier `docker network ls` |
