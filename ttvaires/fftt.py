"""Accès en lecture à l'API publique de la FFTT (apiv2.fftt.com).

C'est l'API qu'utilisent les pages publiques de consultation des championnats sur
monclub.fftt.com : poules, rencontres, feuilles de match, compétitions et parties de chaque
joueur (toutes compétitions) sont lisibles sans identifiant. Les listes de licenciés d'un club,
elles, ne le sont pas.
"""

import json
import re
from datetime import date, timedelta
from urllib.parse import quote

from .reseau import HEURE, JOUR

API = "https://apiv2.fftt.com/api"
ENTETES = {"Accept": "application/ld+json", "X-Requested-With": None, "Referer": None}
# Identifiant interne de l'API pour les clubs connus (numéro FFTT -> identifiant).
IDS_CLUBS = {"08770250": 12770250}
CHAMPIONNAT_PAR_EQUIPES = "Championnat de France par Equipes"
# Championnats par équipes suivis : un morceau du nom de la compétition dans l'API (« FED_Championnat de France
# par Equipes Masculin », « L08_Championnat de Paris IDF », « Chpt Jeunes par Equipes 77 2526 »)
CHAMPIONNATS = {"france": CHAMPIONNAT_PAR_EQUIPES, "paris": "Championnat de Paris", "jeunes": "Jeunes par Equipes"}
NOMS_CHAMPIONNATS = {"france": "Championnat de France", "paris": "Championnat de Paris", "jeunes": "Championnat des jeunes"}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
# Une feuille de match peut être corrigée après sa saisie (réclamation, validation par la commission) :
# tant que la rencontre a moins de RELECTURE_JOURS jours, sa feuille est relue si elle date de plus de
# RELECTURE_TTL. Au-delà, elle ne change plus : gardée en cache.
RELECTURE_JOURS = 10
RELECTURE_TTL = 6 * HEURE


# ---------------------------------------------------------------------------
# Saison, phase, libellés
# ---------------------------------------------------------------------------

def phase_et_saison(jour):
    debut = jour.year if jour.month >= 7 else jour.year - 1
    return (1 if jour.month >= 7 else 2), f"{debut}-{debut + 1}"


def bornes_phase(jour):
    """Dates de début et de fin de la phase en cours."""
    phase, saison = phase_et_saison(jour)
    annee = int(saison[:4])
    return ("%d-07-01" % annee, "%d-12-31" % annee) if phase == 1 else ("%d-01-01" % (annee + 1), "%d-06-30" % (annee + 1))


def bornes(jour, championnat="france"):
    """Dates à lire pour un championnat : la phase en cours pour le championnat de France (brûlages, résultats
    remis à zéro à chaque phase), toute la saison pour Paris et les jeunes (une seule poule de septembre à juin)."""
    if championnat == "france":
        return bornes_phase(jour)
    annee = int(phase_et_saison(jour)[1][:4])
    return f"{annee}-07-01", f"{annee + 1}-06-30"


def libelle_division(txt):
    """Rend lisibles les codes de division FFTT ('L08_R2' -> 'Régionale 2', 'DEP 3 Ph1' -> 'Départementale 3')."""
    txt = " ".join((txt or "").replace("FED_", "").split())
    txt = re.sub(r"\s+Ph\s*\d$", "", txt)
    txt = re.sub(r"^L\d+_R(\d+)", r"Régionale \1", txt)
    txt = re.sub(r"^PRE-REG\b", "Pré-régionale", txt)
    txt = re.sub(r"^DEP (\d+)", r"Départementale \1", txt)
    # Championnat de Paris IDF : « L08_Honneur », « L08_Promo Honneur », « L08_2eme Division »
    txt = re.sub(r"^L\d+_", "", txt)
    txt = re.sub(r"^Promo\.? Honneur$", "Promotion d'Honneur", txt, flags=re.I)
    txt = re.sub(r"^Promo\.? Excellence$", "Promotion Excellence", txt, flags=re.I)
    txt = re.sub(r"^(\d)(?:e|ère|eme|ème|ere|er) Division$", r"Division \1", txt, flags=re.I)
    return txt


def division_courte(txt):
    """Abréviation d'une division : 'DEP 1 Ph1' -> 'D1', 'D1 Championnat Feminin 77/94' -> 'D1',
    'L08_R2' -> 'R2', 'PRE-REG' -> 'PR', 'Nationale 1' -> 'N1'. Vide si inconnue."""
    t = " ".join((txt or "").replace("FED_", "").upper().split())
    for motif, forme in ((r"^(?:DEP|D)\s*(\d+)\b", "D{}"), (r"^L\d+_R(\d+)", "R{}"), (r"^R(?:EGIONALE|ÉGIONALE)?\s*(\d+)\b", "R{}"),
                         # « PRE REG D Phase 1 77/94 » (pré-régionale dames), « PN Messieurs phase 1 » (06/12/2026)
                         (r"^(?:[LD]\d+_)?PRE[- ]?REG", "PR"), (r"^(?:[LD]\d+_)?PRE[- ]?NAT", "PN"),
                         (r"^(?:[LD]\d+_)?PN\b", "PN"), (r"^N(?:ATIONALE)?\s*(\d+)\b", "N{}"),
                         (r"^L\d+_PROMO\.? HONNEUR", "PH"), (r"^L\d+_HONNEUR", "HO"), (r"^L\d+_PROMO\.? EXCELLENCE", "PE"),
                         (r"^L\d+_EXCELLENCE", "EX"), (r"^L\d+_(\d)\w* DIVISION", "D{}")):
        m = re.search(motif, t)
        if m:
            return forme.format(*m.groups())
    return ""


def jour_habituel(dates):
    jours = [date.fromisoformat(d).weekday() for d in dates if d]
    return JOURS[max(set(jours), key=jours.count)] if jours else None


def numero_equipe(nom):
    """'VAIRES CVTT 2' -> 2 ; 'VAIRES CVTT (3)' -> 3 (équipes du championnat de Paris dans l'API)."""
    m = re.search(r"\(?(\d+)\)?\s*$", nom or "")
    return int(m[1]) if m else None


# ---------------------------------------------------------------------------
# Lecture de l'API
# ---------------------------------------------------------------------------

def json_valide(texte):
    return texte.lstrip().startswith("{") and '"@context"' in texte[:300]


def lire(client, chemin, ttl=JOUR):
    return json.loads(client.get(API + chemin, ttl=ttl, entetes=ENTETES, valide=json_valide))


def lire_tout(client, chemin, ttl=JOUR):
    """Tous les éléments d'une liste paginée."""
    elements, page = [], chemin
    while page:
        d = lire(client, page, ttl)
        elements += d.get("hydra:member", [])
        suivante = d.get("hydra:view", {}).get("hydra:next")
        page = suivante[len("/api"):] if suivante else None
    return elements


def _q(cle):
    return quote(cle, safe="")


def id_interne_club(client, numero, debut_saison):
    """Identifiant interne d'un club. Le répertoire des clubs n'est pas public : on cherche le
    club parmi les rencontres de la 1re journée de son comité départemental."""
    if numero in IDS_CLUBS:
        return IDS_CLUBS[numero]
    comite = f"D{numero[2:4]}"
    rencontres = lire_tout(client, f"/sport_matches?{_q('division.organization.identifier')}={comite}"
                                   f"&{_q('day.position')}=1&{_q('date[after]')}={debut_saison}&itemsPerPage=200", 30 * JOUR)
    for r in rencontres:
        for cote in ("homeOpponent", "awayOpponent"):
            for club in equipe(r, cote).get("clubs", []):
                if club.get("identifier") == numero:
                    return club["id"]
    raise ValueError(f"club {numero} introuvable dans l'API FFTT")


def rencontres_club(client, id_club, debut, fin, ttl, championnat="france"):
    """Rencontres d'un championnat par équipes (france, paris, jeunes) d'un club entre deux dates (sans le détail)."""
    filtre = (f"{_q('or[homeOpponent.team.clubs.id]')}={id_club}&{_q('or[awayOpponent.team.clubs.id]')}={id_club}"
              f"&{_q('date[after]')}={debut}&{_q('date[before]')}={fin}&{_q('order[date]')}=asc&itemsPerPage=100")
    rencontres = [r for r in lire_tout(client, f"/sport_matches?{filtre}", ttl) if du_championnat(r, championnat)]
    return sorted(rencontres, key=lambda r: (r["date"], r["id"]))  # l'API ne garantit pas l'ordre à date égale


def rencontres_poule(client, id_poule, ttl):
    return sorted(lire_tout(client, f"/sport_matches?{_q('pool.id')}={id_poule}&itemsPerPage=100", ttl),
                  key=lambda r: (r["date"], r["id"]))


def details(client, rencontres, aujourdhui, etats=None):
    """Détail (score, joueurs, parties) des rencontres déjà jouées : {id: détail}.

    Une rencontre dont le résultat n'est pas encore saisi est retentée au lancement suivant ;
    une feuille complète est relue tant que la rencontre est récente (corrections), puis gardée
    en cache indéfiniment. Si `etats` est fourni, l'état de chaque rencontre y est noté (voir
    verifications.etat_detail) : complet, forfait, non saisi...
    """
    from .verifications import OK, etat_detail

    jouees = {r["id"]: r["date"][:10] for r in rencontres if r["date"][:10] <= aujourdhui
              and r.get("homeOpponent") and r.get("awayOpponent")}
    chemins = {i: f"{API}/sport_matches/{i}" for i in sorted(jouees)}
    limite = (date.fromisoformat(aujourdhui) - timedelta(days=RELECTURE_JOURS)).isoformat()
    recentes = [chemins[i] for i in chemins if jouees[i] >= limite]
    pages = client.get_plusieurs([chemins[i] for i in chemins if jouees[i] < limite], ttl=None,
                                 message="feuilles de match", entetes=ENTETES, valide=json_valide)
    # Si l'API ne répond pas, la dernière copie lue d'une feuille récente sert quand même.
    pages.update(client.get_plusieurs(recentes, ttl=RELECTURE_TTL, message="feuilles de match récentes",
                                      entetes=ENTETES, valide=json_valide, perime_si_erreur=True))
    resultat = {}
    for i, chemin in chemins.items():
        d = json.loads(pages[chemin]) if pages.get(chemin) else None
        etat = etat_detail(d)
        if etats is not None:
            etats[i] = etat
        if etat in OK:
            resultat[i] = d
        else:
            client.oublier(chemin)
    return resultat


# ---------------------------------------------------------------------------
# Lecture des objets de l'API
# ---------------------------------------------------------------------------

def championnat_par_equipes(rencontre):
    return CHAMPIONNAT_PAR_EQUIPES in rencontre["division"].get("contest", {}).get("name", "")


def du_championnat(rencontre, championnat="france"):
    return CHAMPIONNATS[championnat].lower() in ((rencontre.get("division") or {}).get("contest") or {}).get("name", "").lower()


def feminin(rencontre):
    nom = rencontre["division"].get("contest", {}).get("name", "")
    return bool(re.search(r"F[ée]minin", nom))


def equipe(rencontre, cote):
    return (rencontre.get(cote) or {}).get("team") or {}


def club_de(equipe_api):
    """(numéro FFTT, identifiant interne, nom) du club d'une équipe."""
    clubs = equipe_api.get("clubs") or [{}]
    return clubs[0].get("identifier"), clubs[0].get("id"), clubs[0].get("name")


def joueur(licence):
    personne = licence.get("person") or {}
    return {
        "licence": licence.get("identifier"),
        "nom": f"{personne.get('familyName', '')} {personne.get('givenName', '')}".strip(),
        "nom_famille": personne.get("familyName", ""), "prenom": personne.get("givenName", ""),
        "points": licence.get("points"),
    }


def heure(rencontre):
    h = (rencontre.get("time") or "")[11:16]
    return h or None
