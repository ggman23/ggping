# Copies de secours des sauvegardes de phase

Copies des sauvegardes de chaque phase des clubs du 77 (`ttvaires/sauvegarde.py`), prises sur le site publié
(`sauvegardes/…json.gz.chiffre`, accueil du site) : elles restent dans le dépôt même si le site est cassé ou refait.

- Chiffrées avec le **mot de passe du site**, comme sur le site : rien n'y est lisible sans lui.
- Lire une copie sur le PC : `python -m ttvaires.sauvegarde lire sauvegardes/<fichier>.chiffre` (mot de passe du site
  dans la variable d'environnement `MOT_DE_PASSE_SITE`) écrit le JSON lisible à côté (ne pas l'ajouter au dépôt).
- Contenu : toutes les poules où joue un club du 77, leurs rencontres et feuilles de match complètes, et les données
  de la page Clubs du 77 à la fin de la phase.

| Fichier | Copié le | Contenu |
|---|---|---|
| `sauvegarde_77_2026-2027-P1.json.gz.chiffre` | 15/12/2026 | phase 1 2026-2027 : 67 poules, 1 815 feuilles de match (7 rencontres pas encore saisies) |

La sauvegarde en ligne d'une phase se complète seule pendant 60 jours après la fin de la phase (rencontres saisies en
retard), puis ne change plus : la recopier ici une fois figée (phase 1 2026-2027 : mi-février 2027).
