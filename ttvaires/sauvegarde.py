"""Sauvegarde de chaque phase des clubs du 77 (06/12/2026).

Demande : « faire une vraie sauvegarde de la phase 1, comme ça même dans 2 ans ça pourra rester intéressant d'aller
chercher des infos ». À chaque mise à jour « Clubs du 77 » (ou « Tout »), un fichier par phase :
sauvegarde_77_<saison>-P<phase>.json.gz, publié chiffré avec le mot de passe du site
(sauvegardes/<nom>.chiffre, téléchargeable depuis l'accueil du site comme l'Excel) et repris à chaque mise à jour
comme les archives des journées : il reste en ligne d'une saison à l'autre.

Contenu (JSON compressé) : pour chaque poule où joue un club du 77 (toutes divisions, masculines et féminines), la
poule telle que la donne l'API de la FFTT, ses rencontres et leurs feuilles de match complètes (joueurs, points,
parties, manches) ; pour la phase en cours, en plus, les données de la page Clubs du 77 (clubs, équipes, joueurs et
leurs points, points virtuels, pré-régionale, montées et descentes). Les feuilles sont celles déjà lues pour la page
(cache de l'outil) : la sauvegarde ne coûte presque aucune requête.

Phase précédente : tant que la nouvelle phase a moins de JOURS_PHASE_PRECEDENTE jours, sa sauvegarde est refaite
aussi (poules et feuilles relues à ses dates, gardées en cache), pour qu'elle contienne bien la dernière journée ;
ensuite elle ne change plus.

Lire une sauvegarde sur le PC : python -m ttvaires.sauvegarde lire <fichier .chiffre> (mot de passe du site dans la
variable d'environnement MOT_DE_PASSE_SITE) écrit le JSON à côté.
"""

import argparse
import gzip
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from . import fftt
from .reseau import JOUR, ErreurReseau

PREFIXE = "sauvegarde_77_"
JOURS_PHASE_PRECEDENTE = 60


def nom_fichier(saison, phase):
    return f"{PREFIXE}{saison}-P{phase}.json.gz"


def _poules_completes(client, poules, aujourdhui):
    """Chaque poule : ses informations, ses rencontres et leurs feuilles de match (objets de l'API, sans changement)."""
    res, manquantes = [], 0
    for p in poules:
        if not p.get("id"):
            continue
        try:
            info = fftt.lire(client, f"/pools/{p['id']}", ttl=7 * JOUR)
            rencontres = fftt.rencontres_poule(client, p["id"], ttl=JOUR)
        except ErreurReseau:
            manquantes += 1
            continue
        feuilles = fftt.details(client, rencontres, aujourdhui.isoformat())
        res.append({"id": p["id"], "division": p.get("division"), "niveau": p.get("niveau"), "feminin": p.get("feminin"),
                    "nom": p.get("nom"), "poule": info, "rencontres": rencontres,
                    "feuilles": {str(k): v for k, v in feuilles.items()}})
    return res, manquantes


def contenu(client, poules, saison, phase, aujourdhui, page=None):
    poules_c, manquantes = _poules_completes(client, poules, aujourdhui)
    return {"sauvegarde": "clubs du 77", "saison": saison, "phase": phase, "faite_le": aujourdhui.isoformat(),
            "poules": poules_c, "poules_non_lues": manquantes, "page_clubs_du_77": page}


def ecrire(donnees, dossier):
    """Écrit le JSON compressé (gzip, horodatage fixe : même contenu, même fichier) ; renvoie son chemin."""
    chemin = Path(dossier) / nom_fichier(donnees["saison"], donnees["phase"])
    chemin.parent.mkdir(parents=True, exist_ok=True)
    brut = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    chemin.write_bytes(gzip.compress(brut, compresslevel=9, mtime=0))
    return chemin


def sauvegarder(client, page, dossier, aujourdhui=None):
    """Sauvegarde de la phase en cours (page : les données de la page Clubs du 77) et, au début d'une phase, de la
    précédente. Renvoie les chemins des fichiers écrits. Jamais bloquant."""
    from .departement import clubs_du_departement, equipes_et_poules
    aujourdhui = aujourdhui or date.today()
    fichiers = []
    try:
        d = contenu(client, page.get("poules", []), page["saison"], page["phase"], aujourdhui, page)
        fichiers.append(ecrire(d, dossier))
        nb = sum(len(p["feuilles"]) for p in d["poules"])
        print(f"  sauvegarde {page['saison']} phase {page['phase']} : {len(d['poules'])} poules, {nb} feuilles de match, "
              f"{fichiers[-1].stat().st_size // 1024} Ko", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::Sauvegarde de la phase : non faite ({type(e).__name__} : {e})", flush=True)
    debut = date.fromisoformat(fftt.bornes_phase(aujourdhui)[0])
    if (aujourdhui - debut).days <= JOURS_PHASE_PRECEDENTE:
        try:
            veille = debut - timedelta(days=1)
            phase, saison = fftt.phase_et_saison(veille)
            p_debut, p_fin = fftt.bornes_phase(veille)
            clubs = clubs_du_departement(client, p_debut)
            _, poules = equipes_et_poules(client, clubs, p_debut, p_fin)
            d = contenu(client, list(poules.values()), saison, phase, aujourdhui)
            fichiers.append(ecrire(d, dossier))
            print(f"  sauvegarde {saison} phase {phase} (phase précédente) : {len(d['poules'])} poules, "
                  f"{sum(len(p['feuilles']) for p in d['poules'])} feuilles de match", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::Sauvegarde de la phase précédente : non faite ({type(e).__name__} : {e})", flush=True)
    return fichiers


def lire(chemin, mot_de_passe):
    """Contenu d'une sauvegarde publiée (fichier .chiffre du site) ou d'un .json.gz."""
    from . import publier
    donnees = Path(chemin).read_bytes()
    if str(chemin).endswith(".chiffre"):
        donnees = publier.dechiffrer(donnees, publier.cle(mot_de_passe))
    return json.loads(gzip.decompress(donnees))


def main():
    parser = argparse.ArgumentParser(description="Sauvegardes des clubs du 77")
    sous = parser.add_subparsers(dest="action", required=True)
    l = sous.add_parser("lire", help="déchiffrer une sauvegarde publiée et écrire le JSON à côté")
    l.add_argument("fichier")
    args = parser.parse_args()
    mdp = os.environ.get("MOT_DE_PASSE_SITE")
    if args.action == "lire":
        if str(args.fichier).endswith(".chiffre") and not mdp:
            sys.exit("Mot de passe du site absent : variable d'environnement MOT_DE_PASSE_SITE.")
        d = lire(args.fichier, mdp)
        sortie = Path(str(args.fichier).removesuffix(".chiffre").removesuffix(".gz"))
        sortie.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{sortie} : {len(d['poules'])} poules, {sum(len(p['feuilles']) for p in d['poules'])} feuilles de match")


if __name__ == "__main__":
    main()
