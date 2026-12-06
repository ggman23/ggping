"""Onglet « Pré-régionale » de la page Clubs du 77 (06/12/2026) : compositions des équipes de PR et de D1 (noms fictifs)."""

import json
from datetime import date

from ttvaires import fftt, preregionale

VAIRES = "08770250"


def _equipe(nom, club, position=None):
    return {"name": nom, "position": position, "clubs": [{"identifier": club, "id": 1, "name": nom.rsplit(" ", 1)[0]}]}


def _licence(lic, nom, prenom, points):
    return {"player": {"identifier": lic, "points": points, "person": {"familyName": nom, "givenName": prenom}}}


A1, B1, C2, D1 = _equipe("ALPHA 1", "08770001", 1), _equipe("BETA 1", "08770002", 1), _equipe("GAMMA 2", "08770003", 2), _equipe("DELTA 1", "08770004", 1)
V1, E1 = _equipe("CVTT VAIRES 1", VAIRES, 1), _equipe("EPSILON 3", "08770005", 3)


def _rencontre(id_, dom, ext, journee, jour, division="PRE-REG Ph1"):
    return {"id": id_, "homeOpponent": {"team": dom}, "awayOpponent": {"team": ext}, "day": {"position": journee},
            "date": f"2026-{jour}T00:00:00", "division": {"name": division, "contest": {"name": "FED_Championnat de France par Equipes Masculin"}}}


def _feuille(r, dom, ext, score):
    return {**r, "homePoints": 3 if score[0] > score[1] else 1, "awayPoints": 3 if score[1] > score[0] else 1,
            "homeGamePoints": score[0], "awayGamePoints": score[1],
            "homeSheetMatches": [_licence(*j) for j in dom], "awaySheetMatches": [_licence(*j) for j in ext]}


ALPHA = [("1", "AUBERT", "Paul", 1650), ("2", "BLANC", "Luc", 1500), ("3", "CARON", "Marc", 1420), ("4", "DIDIER", "Hugo", 1300)]
BETA = [("11", "EVRARD", "Jean", 1250), ("12", "FABRE", "Léo", 1200), ("13", "GILLET", "Tom", 1100), ("14", "HUBERT", "Noé", 1000)]
R_PR = [_rencontre(1, A1, B1, 1, "09-25"), _rencontre(2, C2, D1, 1, "09-25"), _rencontre(3, B1, C2, 2, "10-02"), _rencontre(4, D1, A1, 2, "10-02"),
        _rencontre(5, A1, C2, 3, "12-18")]  # J3 à venir
FEUILLES = {
    1: _feuille(R_PR[0], ALPHA, BETA, [28, 14]),
    2: _feuille(R_PR[1], [("21", "IMBERT", "Max", 1350)] * 1 + [("22", "JOLY", "Rémi", 1340)], [("31", "KLEIN", "Yves", 1380)], [21, 21]),
    3: _feuille(R_PR[2], BETA[:3] + [("15", "LEROY", "Paul", 1600)], [("21", "IMBERT", "Max", 1360)], [26, 16]),
    # J2 : ALPHA sans son n° 1, avec un remplaçant
    4: _feuille(R_PR[3], [("31", "KLEIN", "Yves", 1390)], ALPHA[1:] + [("5", "MOREL", "Eric", 1150)], [12, 30]),
}
R_D1 = [_rencontre(9, V1, E1, 1, "09-26", "DEP 1 Ph1")]
FEUILLES[9] = _feuille(R_D1[0], [("41", "NOEL", "Jean", 1350)], [("51", "OLIVE", "Tim", 1200)], [30, 12])
POULES = {
    100: {"id": 100, "division": "Pré-régionale", "niveau": "PR", "feminin": False, "nom": "1",
          "equipes": [{"nom": t["name"], "club": t["clubs"][0]["identifier"]} for t in (A1, B1, C2, D1)]},
    200: {"id": 200, "division": "Départementale 1", "niveau": "D1", "feminin": False, "nom": "1",
          "equipes": [{"nom": t["name"], "club": t["clubs"][0]["identifier"]} for t in (V1, E1)]},
    300: {"id": 300, "division": "Départementale 2", "niveau": "D2", "feminin": False, "nom": "1", "equipes": []},
    400: {"id": 400, "division": "Départementale 1", "niveau": "D1", "feminin": True, "nom": "1", "equipes": []},
}


class Client:
    def __init__(self):
        self.demandes = []

    def get(self, chemin, ttl=None, entetes=None, valide=None, perime_si_erreur=False):
        self.demandes.append(chemin)
        if "/sport_matches?" in chemin:
            poule = int(chemin.split("=")[1].split("&")[0])
            return json.dumps({"@context": "x", "hydra:member": R_PR if poule == 100 else R_D1})
        if "/pools/" in chemin:
            poule = int(chemin.rsplit("/", 1)[1])
            equipes = (A1, B1, C2, D1) if poule == 100 else (V1, E1)
            return json.dumps({"@context": "x", "poolOpponents": [{"opponent": {"team": t}} for t in equipes]})
        i = int(chemin.rsplit("/", 1)[1])
        return json.dumps({"@context": "x", **FEUILLES[i]})

    def get_plusieurs(self, chemins, ttl=None, message=None, **options):
        return {c: (self.get(c) if int(c.rsplit("/", 1)[1]) in FEUILLES else None) for c in chemins}

    def oublier(self, chemin):
        pass


def test_poules_suivies_pre_regionale_puis_d1_masculines():
    suivies = preregionale.poules_suivies(list(POULES.values()), VAIRES)
    assert [(p["id"], p["vaires"]) for p in suivies] == [(100, False), (200, True)]   # ni la D2, ni la D1 féminine


def test_compositions_classement_et_force_des_equipes():
    # Points mensuels (liste des licenciés) et virtuels connus pour certains joueurs
    joueurs = {"08770001": [{"licence": "1", "points": 1700, "loisir": False}, {"licence": "2", "points": 1480, "loisir": False}],
               "08770002": [{"licence": "15", "points": 1620, "loisir": False}]}
    virtuels = {"1": [1712.4, 12.4, 5, 1], "15": [1590.0, -10.0, 2, 3]}
    d = preregionale.analyser(Client(), POULES, joueurs, virtuels, VAIRES, date(2026, 12, 6))
    assert [p["id"] for p in d["poules"]] == [100, 200] and d["erreurs"] == 0
    pr = d["poules"][0]
    assert (pr["division"], pr["niveau"], pr["vaires"], pr["journees"]) == ("Pré-régionale", "PR", False, 2)
    alpha = next(e for e in pr["equipes"] if e["nom"] == "ALPHA 1")
    assert (alpha["rang"], alpha["points"], alpha["joues"], alpha["v"]) == (1, 6, 2, 2)
    # Le plus souvent alignés d'abord (à égalité : les mieux classés aujourd'hui) ; le remplaçant de la J2 en dernier
    assert [(j["nom"], j["matchs"]) for j in alpha["joueurs"]] == [
        ("BLANC Luc", 2), ("CARON Marc", 2), ("DIDIER Hugo", 2), ("AUBERT Paul", 1), ("MOREL Eric", 1)]
    aubert = alpha["joueurs"][3]
    assert (aubert["mensuels"], aubert["feuille"], aubert["virt"], aubert["prog"]) == (1700, 1650, 1712, 12)
    assert alpha["joueurs"][4]["mensuels"] is None and alpha["joueurs"][4]["feuille"] == 1150   # pas dans les listes : la feuille
    # Composition type : les 4 plus alignés ; moyenne de leurs points actuels (mensuels, sinon la feuille)
    assert alpha["type"] == [0, 1, 2, 3] and alpha["moy_type"] == round((1480 + 1420 + 1300 + 1700) / 4)
    # Compositions par journée : indices dans la liste des joueurs, points de la feuille, score de l'équipe d'abord
    assert [(c["j"], c["dom"], c["contre"], c["score"], c["joueurs"]) for c in alpha["compos"]] == [
        (1, True, "BETA 1", [28, 14], [3, 0, 1, 2]), (2, False, "DELTA 1", [30, 12], [0, 1, 2, 4])]
    assert alpha["moy_feuilles"] == round((1467.5 + 1342.5) / 2) and alpha["max_feuilles"] == 1468
    beta = next(e for e in pr["equipes"] if e["nom"] == "BETA 1")
    assert beta["joueurs"][0]["nom"] == "EVRARD Jean" and next(j for j in beta["joueurs"] if j["nom"] == "LEROY Paul")["virt"] == 1590
    # La poule de Vaires 1 (D1) sert de repère
    d1 = d["poules"][1]
    assert d1["vaires"] and [e["vaires"] for e in d1["equipes"]] == [True, False]


def test_sans_poule_de_pr_ni_de_d1():
    assert preregionale.analyser(Client(), {300: POULES[300]}, {}, {}, VAIRES, date(2026, 12, 6)) is None


def test_la_page_des_clubs_du_77_garde_les_donnees_de_l_onglet():
    from pathlib import Path
    source = (Path(__file__).resolve().parent.parent / "ttvaires" / "departement.py").read_text(encoding="utf-8")
    assert '"preregionale": phase2' in source and "from .preregionale import analyser" in source
    assert fftt.division_courte("PRE-REG Ph1") == "PR"


def test_onglet_de_la_page_77_et_de_la_v2():
    """L'onglet « Pré-régionale » de /77/ (comparaison avec Vaires 1, poule par poule, fiche d'une équipe) et son miroir
    dans la v2 (sous-rubrique de l'onglet Équipes)."""
    from pathlib import Path
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    page = (racine / "gabarit_77.html").read_text(encoding="utf-8")
    for texte in ('data-vue="preregionale"', "function vuePreregionale()", "Ce qui attend Vaires 1 en phase 2", "Poule par poule",
                  "Composition type (les", "Compositions, journée par journée", 'id="pr-poule"', "data-pr-filtre", "data-pr-equipe",
                  "preregionale: vuePreregionale", '<span class="court">Pré-rég.</span>'):
        assert texte in page, texte
    v2 = (racine / "v2" / "77" / "index.html").read_text(encoding="utf-8")
    for texte in ("function preregionale(d)", "function poulePR(d, id)", "function equipePR(d, cle)", "Ce qui attend Vaires 1 en phase 2",
                  'h.startsWith("preregionale/poule/")', "data-prf"):
        assert texte in v2, texte
    assert '["prereg", "Pré-régionale", "77/#preregionale"]' in (racine / "v2" / "commun.js").read_text(encoding="utf-8")


def test_montees_et_descentes_du_reglement_du_comite_77():
    """Article 5.1 du règlement du championnat par équipes du comité 77 : en D1, le 1er de chaque poule monte (le 2e s'il se
    désiste) ; en PR, montée en R3 décidée par la ligue, le dernier descend toujours ; filtre « En PR en phase 2 »."""
    from pathlib import Path
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    for f in ("gabarit_77.html", "v2/77/index.html"):
        page = (racine / f).read_text(encoding="utf-8")
        for texte in ("function statutPR(e)", '"monte en PR"', '"monte si un 1er se désiste"', '"R3 ? (décision de la ligue)"',
                      '"descend en D1"', '"descente possible"', "const enPR2 = (e) =>", "En PR en phase 2", "article 5.1"):
            assert texte in page, (f, texte)
