---
type: carte
personnalise: non
mis_a_jour: 2026-01-01
---
# Carte de MIND

Cette note est le mode d'emploi du coffre. L'assistant la lit au début de chaque conversation (outil `mind_carte`) et s'y conforme. Elle se modifie comme n'importe quelle note : quand la structure change, on met la carte à jour.

## Univers

Un univers est un dossier de premier niveau. Chaque univers est étanche : une note ne vit que dans un seul univers.

| Dossier | Univers | Ce qu'on y range |
|---|---|---|
| `10_Pro` | pro | Travail : projets, réunions, contacts professionnels, veille |
| `20_Perso` | perso | Vie personnelle : projets, idées, proches, démarches |

Pour ajouter un univers : créer un dossier numéroté (`30_Association`, `40_Etudes`...) et ajouter sa ligne ici.

## Arborescence

```
00_CARTE.md          cette carte
00_Inbox/            captures rapides à trier (tout ce dont la place n'est pas évidente)
00_Journal/          une note par jour ou par semaine, datée
10_Pro/
  Projets/<Nom-du-projet>/<Nom-du-projet>.md   fiche du projet, puis ses notes dans le même dossier
  Reunions/          comptes rendus hors projet
  Personnes/         une note par contact
  Veille/            articles, lectures, apprentissages
  _Archives/         projets terminés
20_Perso/
  Projets/  Idees/  Personnes/  _Archives/
90_Modeles/          gabarits de notes (non indexés par la recherche)
_Corbeille/          notes retirées (rien n'est jamais supprimé)
```

## Propriétés d'une note

Chaque note commence par un en-tête entre deux lignes `---` :

```
---
type: note            # projet, note, reunion, personne, idee, veille, journal
date: 2026-01-15      # date de l'événement ou de la capture
projet: "[[Nom-de-la-fiche-projet]]"   # seulement si la note appartient à un projet
statut: en-cours      # facultatif : en-cours, en-attente, termine
tags: [budget, client]
---
```

## Règles de classement

1. **Chercher avant de créer.** Si une note existe déjà sur le sujet, on la complète (`mind_ecrire` en mode ajouter, ou `mind_modifier`).
2. **Un doute sur la place : `00_Inbox`.** Une question à l'utilisateur vaut mieux qu'un mauvais classement.
3. **Une note liée à un projet va dans le dossier du projet** et porte la propriété `projet`.
4. **Nom de fichier lisible** : `2026-01-15 Sujet de la note.md` pour ce qui est daté (réunion, journal, capture), `Sujet.md` pour ce qui dure (personne, fiche, procédure).
5. **Une note se comprend seule** : date, contexte, personnes, décision, suite à donner.
6. **Jamais de secret** : ni mot de passe, ni clé, ni numéro de carte.
7. **Rien n'est supprimé** : `mind_corbeille` déplace dans `_Corbeille`.

## Fiche projet et liens

- Un projet = un dossier `Projets/<Nom-du-projet>/` contenant une fiche du même nom (`type: projet`). Ce nom est **unique dans tout le coffre** : c'est lui qu'on écrit dans `projet: "[[Nom-du-projet]]"`.
- Le serveur refuse une note dont le projet n'existe pas et propose les fiches existantes. Pour un nouveau projet : créer d'abord sa fiche (gabarit `90_Modeles/projet.md`), avec l'accord de l'utilisateur.
- Dans le texte, relier les notes entre elles : `[[Prénom Nom]]`, `[[Nom-du-projet]]`, `[[2026-01-15 Réunion budget]]`.
- Pour tout retrouver sur un projet ou une personne : `mind_liens`.
- Pour renommer ou déplacer : toujours `mind_deplacer`, qui réécrit les liens.

## Recherche

- `mind_chercher` : recherche par le sens, sur tout le coffre sauf `_Corbeille` et `90_Modeles`. L'index se met à jour 15 secondes après chaque écriture et toutes les 2 heures.
- `mind_chercher_texte` : un mot ou une référence exacte.

## Personnalisation

`personnalise: non` signifie que cette structure est le modèle générique livré avec MIND. À la première utilisation, l'assistant propose de l'adapter (renommer les univers, ajouter des dossiers, préciser les règles), met cette carte à jour et passe la propriété à `oui`.
