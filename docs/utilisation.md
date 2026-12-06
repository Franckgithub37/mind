# Utiliser MIND au quotidien

## Les phrases qui marchent

| Vous dites | Ce qui se passe |
|---|---|
| "Note que..." / "Retiens que..." / "Range ça dans MIND" | l'assistant choisit le dossier d'après la carte, écrit la note, vous dit où |
| "Qu'est-ce que j'ai sur... ?" / "Qu'avait-on décidé pour... ?" | recherche par le sens, puis lecture de la note |
| "Cherche exactement le mot..." | recherche par mot exact |
| "Montre-moi tout ce qui touche au projet X / à Claire" | liens et rétroliens |
| "Crée le projet X" | une fiche projet au nom unique, à laquelle les notes se rattachent |
| "Renomme / déplace..." | déplacement avec réécriture de tous les liens |
| "Trie ma boîte de réception MIND" | classement des notes en attente |
| "Fais un état des lieux de MIND" | liens morts, doublons, état de la recherche et des sauvegardes |
| "Mets ça à la corbeille" | rien n'est supprimé, tout se récupère |

## La structure du coffre

```
00_CARTE.md      le mode d'emploi du coffre, lu par l'assistant à chaque conversation
00_Inbox/        à trier
00_Journal/      une note par jour ou par semaine
10_Pro/          Projets, Reunions, Personnes, Veille, _Archives
20_Perso/        Projets, Idees, Personnes, _Archives
90_Modeles/      gabarits de notes
_Corbeille/      rien n'est supprimé
```

Elle est générique à la livraison. Dites "Personnalise mon second cerveau" : l'assistant pose trois questions, renomme ou ajoute des univers et des dossiers, et met la carte à jour. Ensuite elle se complète à l'usage.

## Les règles que le serveur fait respecter

- Une note de projet porte `projet: "[[Nom-du-projet]]"`. Si la fiche n'existe pas, l'écriture est refusée et les fiches existantes sont proposées.
- Le nom d'une fiche projet est unique dans tout le coffre.
- Une note modifiée entre-temps n'est pas écrasée.
- Aucun fichier ne peut être lu ou écrit hors du coffre.

## Les bons réflexes

- Une note, un sujet, un titre parlant, une date.
- Citez personnes et projets entre doubles crochets : `[[Claire Martin]]`.
- Jamais de mot de passe, de clé ou de numéro de carte dans une note.
- Videz `00_Inbox` une fois par semaine.
- Laissez l'écriture sur "demander" les premiers jours, puis passez en "toujours autoriser".

## Les commandes du serveur

| Commande | Rôle |
|---|---|
| `mind etat` | résumé : services, recherche, sauvegarde, disque |
| `mind diagnostic` | contrôle complet, sans aucun secret |
| `mind acces` | adresse du connecteur et mot de passe initial (`--effacer` une fois noté) |
| `mind motdepasse` | nouveau mot de passe, tous les assistants déconnectés |
| `mind deconnecter` | déconnecte tous les assistants |
| `mind sauvegarde`, `mind sauvegardes` | sauvegarde immédiate, liste |
| `mind restaurer <fichier> --oui` | retour à une sauvegarde ; l'état actuel est mis de côté |
| `mind historique [n]` | dernières versions des notes |
| `mind journaux`, `mind redemarrer`, `mind reindexer`, `mind miseajour` | entretien |
