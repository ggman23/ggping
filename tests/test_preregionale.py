"""Onglet « Pré-régionale » de la page Clubs du 77 (06/12/2026) : compositions des équipes de PR et de D1 (noms fictifs)."""

import json
from datetime import date
from pathlib import Path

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
    """L'onglet « Pré-régionale » de /77/ (le niveau, une ligne par équipe ; poule par poule ; fiche d'une équipe) et son
    miroir dans la v2 (sous-rubrique de l'onglet Équipes)."""
    from pathlib import Path
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    page = (racine / "gabarit_77.html").read_text(encoding="utf-8")
    for texte in ('data-vue="preregionale"', "function vuePreregionale()", "Le niveau en pré-régionale (phase 2)", "Poule par poule",
                  "Composition type (les", "Compositions, journée par journée", 'id="pr-poule"', "data-pr-equipe", 'class="niveau-pr"',
                  "preregionale: vuePreregionale", '<a href="#preregionale" data-vue="preregionale">Phase 2</a>', '(l[cClts] || []).join("-")', "l.court || l.nom"):
        assert texte in page, texte
    v2 = (racine / "v2" / "77" / "index.html").read_text(encoding="utf-8")
    for texte in ("function preregionale(d)", "function poulePR(d, id)", "function equipePR(d, cle)", "tableau niveau-pr",
                  'h.startsWith("preregionale/poule/")', '(l[cClts] || []).join("-")', "pastilleStatut(l.statut)"):
        assert texte in v2, texte
    assert '["prereg", "Pré-régionale", "77/#preregionale"]' in (racine / "v2" / "commun.js").read_text(encoding="utf-8")


def _poule(niveau, points, joues=6):
    return {"niveau": niveau, "equipes": [{"nom": f"E{i}", "rang": i, "points": p, "joues": joues} for i, p in enumerate(points, 1)]}


def test_statuts_a_la_fin_de_la_phase_article_5_1():
    """Une journée à jouer (poules de 8 : 7 journées) : de 1 à 3 points de plus chacune. PR : descend si dernière à coup
    sûr, monte (R3, selon la ligue) si première à coup sûr, indécis si elle peut finir dernière ou finira avant-dernière ;
    D1 : monte si première à coup sûr, indécis si elle peut encore l'être."""
    st = preregionale.statuts(_poule("PR", [18, 15, 12, 11, 11, 10, 9, 6]))
    assert st == {"E1": "monte", "E2": "maintien", "E3": "maintien", "E4": "maintien", "E5": "maintien", "E6": "maintien",
                  "E7": "maintien", "E8": "descend"}
    # 9 et 7 : la 7e peut encore finir dernière (égalité possible : le départage n'est pas simulé)
    st = preregionale.statuts(_poule("PR", [18, 18, 12, 11, 11, 10, 9, 7]))
    assert (st["E1"], st["E7"], st["E8"]) == ("maintien", "indecis", "indecis")
    # Phase finie : le classement compte ; l'avant-dernière, indécise (d'autres descentes selon la ligue)
    st = preregionale.statuts(_poule("PR", [21, 18, 15, 14, 12, 11, 10, 8], joues=7))
    assert (st["E1"], st["E6"], st["E7"], st["E8"]) == ("monte", "maintien", "indecis", "descend")
    st = preregionale.statuts(_poule("D1", [18, 16, 14, 12, 11, 10, 8, 6]))
    assert (st["E1"], st["E2"], st["E3"]) == ("indecis", "indecis", None)
    assert preregionale.statuts(_poule("D1", [18, 14, 14, 12, 11, 10, 8, 6]))["E1"] == "monte"


def test_noms_courts_et_niveau_une_ligne_par_equipe():
    assert preregionale.nom_court("VILLEPARISIS TT 1") == "VILLEPARISIS 1"          # sans le sigle quand c'est trop long
    assert preregionale.nom_court("CHELLES TT 4") == "CHELLES TT 4"
    assert preregionale.nom_court("XI TENNIS DE TABLE 2") == "XI TT 2"
    assert preregionale.nom_court("VAIRES CVTT (3)") == "VAIRES CVTT 3"
    assert preregionale.nom_court("AMIS PONGISTES CRECY LA CHAPELLE 3").endswith(" 3")  # le numéro est toujours gardé
    pr = {"id": 1, "niveau": "PR", "nom": "1", "equipes": [
        {"nom": "ALPHA TT 1", "rang": 1, "moy_type": 1380, "statut": "maintien", "type": [0, 1], "joueurs": [
            {"mensuels": 1450, "feuille": 1400}, {"mensuels": None, "feuille": 1180}]}]}
    d1 = {"id": 2, "niveau": "D1", "nom": "3", "equipes": [
        {"nom": "BETA 1", "rang": 1, "moy_type": 1240, "statut": "monte", "type": [], "joueurs": []},
        {"nom": "GAMMA 2", "rang": 5, "moy_type": 1500, "statut": None, "type": [], "joueurs": []},
        {"nom": "CVTT VAIRES 1", "rang": 4, "moy_type": 1100, "statut": None, "vaires": True, "type": [], "joueurs": []}]}
    niv = preregionale.niveau([pr, d1])
    assert [(l["nom"], l["niveau"], l["moy"], l["clts"], l["statut"]) for l in niv] == [
        ("ALPHA TT 1", "PR", 1380, [14, 11], "maintien"), ("BETA 1", "D1", 1240, [], "monte"), ("CVTT VAIRES 1", "D1", 1100, [], None)]


def test_image_pour_telephone(tmp_path):
    from ttvaires import images
    niv = [{"nom": "ALPHA TT 1", "court": "ALPHA TT 1", "niveau": "PR", "moy": 1380, "clts": [14, 12, 11, 11], "statut": "maintien", "vaires": False},
           {"nom": "CVTT VAIRES 1", "court": "CVTT VAIRES 1", "niveau": "D1", "moy": 1085, "clts": [12, 11, 10, 10], "statut": "indecis", "vaires": True}]
    [(chemin, titre)] = images.image_preregionale({"genere_le": "2026-12-06T10:00", "preregionale": {"niveau": niv}}, tmp_path)
    assert chemin.name == "preregionale_V1.png" and titre == "Pré-régionale : le niveau en phase 2"
    assert images.image_preregionale({"preregionale": None}, tmp_path) == [] and not chemin.exists()
    from ttvaires import publier
    assert publier.GROUPES_A_PART["preregionale_"] == "pré-régionale"


def test_niveau_et_image_en_points_virtuels(tmp_path):
    """06/12/2026 : « la même image mais avec le classement virtuel » (en phase 2, le classement officiel est le dernier
    classement virtuel de la phase 1) : moyenne et classements de la composition type en points virtuels quand ils sont
    connus, sinon les points mensuels ; deuxième image ; bouton Points virtuels / Points mensuels (v1 et v2)."""
    from pathlib import Path
    from ttvaires import images
    pr = {"id": 1, "niveau": "PR", "nom": "1", "equipes": [
        {"nom": "ALPHA TT 1", "rang": 1, "moy_type": 1300, "statut": "maintien", "type": [0, 1], "joueurs": [
            {"mensuels": 880, "feuille": 870, "virt": 934}, {"mensuels": 1210, "feuille": 1200, "virt": None}]}]}
    [l] = preregionale.niveau([pr])
    assert (l["clts"], l["clts_virt"], l["moy_virt"], l["sans_virt"]) == ([12, 8], [12, 9], round((934 + 1210) / 2), 1)
    r = images.image_preregionale({"genere_le": "2026-12-06T10:00", "preregionale": {"niveau": [{**l, "court": l["nom"]}]}}, tmp_path)
    assert [(c.name, t) for c, t in r] == [("preregionale_V1.png", "Pré-régionale : le niveau en phase 2"),
                                          ("preregionale_virtuel_V1.png", "Pré-régionale : le niveau en points virtuels")]
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    page = (racine / "gabarit_77.html").read_text(encoding="utf-8")
    assert "data-pr-points" in page and '["moy_virt", "clts_virt"]' in page and "Points virtuels" in page
    v2 = (racine / "v2" / "77" / "index.html").read_text(encoding="utf-8")
    assert "data-prp" in v2 and '["moy_virt", "clts_virt"]' in v2


def test_rang_et_division_en_couleur():
    """06/12/2026 : un numéro de classement devant chaque équipe (« Vaires 1 serait 31e ») et PR / D1 de deux couleurs, sur
    les deux images et dans l'onglet ; sur téléphone, le statut en symbole (↑ = ? ↓) pour laisser la place au nom."""
    from pathlib import Path
    from ttvaires import images
    assert set(images.DIVISIONS_PR) == {"PR", "D1"} and images.DIVISIONS_PR["PR"] != images.DIVISIONS_PR["D1"]
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    source = (racine / "images.py").read_text(encoding="utf-8")
    assert 'Col("#", 58)' in source and "for rang, l in enumerate(ordre, 1)" in source
    page = (racine / "gabarit_77.html").read_text(encoding="utf-8")
    for texte in ('<td class="rang niv-rang">${i + 1}</td>', 'class="niv-div ${l.niveau === "PR" ? "pr" : "d1"}"', "SYMBOLES_STATUTS", "↑ monte · = maintien · ? indécis · ↓ descend"):
        assert texte in page, texte
    v2 = (racine / "v2" / "77" / "index.html").read_text(encoding="utf-8")
    for texte in ('class="div-pr ${l.niveau === "PR" ? "pr" : "d1"}"', "SYMBOLES_STATUTS", "${i + 1}</td>"):
        assert texte in v2, texte


def _lignes(points, joues=6):
    return [{"libelle": f"E{i}", "rang": i, "points": p, "joues": joues} for i, p in enumerate(points, 1)]


def test_montees_et_descentes_de_tous_les_clubs():
    """06/12/2026 : devenir de chaque équipe d'après le classement de sa poule (une journée à jouer : 1 à 3 points)."""
    from ttvaires import montees
    dv = montees.devenirs(_lignes([18, 15, 12, 11, 11, 10, 9, 6]))
    assert dv == {"E1": "monte", "E2": "maintien", "E3": "maintien", "E4": "maintien", "E5": "maintien", "E6": "maintien",
                  "E7": "maintien", "E8": "descend"}
    dv = montees.devenirs(_lignes([18, 16, 14, 11, 11, 10, 9, 8]))
    # E6 (10 points) peut encore finir à égalité avec la dernière (8 + 3 = 10 + 1) : maintien pas sûr
    assert (dv["E1"], dv["E2"], dv["E3"], dv["E5"], dv["E6"], dv["E7"], dv["E8"]) == (
        "bien_parti", "peut_monter", "maintien", "maintien", "risque", "risque", "risque")
    # Poule serrée : la 2e peut encore monter ou descendre
    dv = montees.devenirs(_lignes([12, 11, 11, 11, 11, 11, 11, 10]))
    assert set(dv.values()) == {"ouvert"}   # tout le monde peut encore finir premier ou dernier
    # Division la plus basse : pas de descente
    dv = montees.devenirs(_lignes([18, 15, 12, 11, 11, 10, 9, 6]), a_division_inferieure=False)
    assert dv["E8"] == "maintien" and dv["E1"] == "monte"
    # Phase finie : le classement compte ; pas encore joué : inconnu
    dv = montees.devenirs(_lignes([21, 18, 15, 14, 12, 11, 10, 8], joues=7))
    assert (dv["E1"], dv["E2"], dv["E7"], dv["E8"]) == ("monte", "maintien", "risque", "descend")
    assert set(montees.devenirs(_lignes([0] * 8, joues=0)).values()) == {"inconnu"}


def test_tableau_et_images_des_montees(tmp_path):
    from pathlib import Path
    from ttvaires import fftt, images, publier
    assert [fftt.division_courte(x) for x in ("PN Messieurs phase 1", "L08_PN Dames phase 1", "PRE REG D Phase 1 77/94")] == ["PN", "PN", "PR"]
    clubs = [{"nom": "ALPHA TENNIS DE TABLE", "court": "ALPHA TT", "numero": "1", "equipes": [
                 {"numero": 1, "feminin": False, "niveau": "R3", "devenir": "bien_parti"}, {"numero": 2, "feminin": False, "niveau": "D1", "devenir": "ouvert"},
                 {"numero": 1, "feminin": True, "niveau": "D1", "devenir": "maintien"}]},
             {"nom": "CVTT VAIRES", "court": "CVTT VAIRES", "numero": "2", "vaires": True, "equipes": [
                 {"numero": n, "feminin": False, "niveau": f"D{n}", "devenir": "descend"} for n in range(1, 22)]}]
    r = images.image_montees({"genere_le": "2026-12-06T10:00", "montees": True, "clubs": clubs}, tmp_path)
    assert [(c.name, t) for c, t in r] == [("montees_77.png", "Clubs du 77 : montées et descentes"),
                                          ("montees_77_femmes.png", "Clubs du 77 : montées et descentes des équipes féminines")]
    assert [c["nom"] for c, _ in images._clubs_montees({"clubs": clubs}, False)] == ["ALPHA TENNIS DE TABLE", "CVTT VAIRES"]   # R3 avant D1
    assert images.image_montees({"montees": False, "clubs": clubs}, tmp_path) == [] and publier.GROUPES_A_PART["montees_"] == "pré-régionale"
    racine = Path(__file__).resolve().parent.parent / "ttvaires"
    page = (racine / "gabarit_77.html").read_text(encoding="utf-8")
    for texte in ("function vueMontees()", "montees: vueMontees", 'const ONGLET_DE = { montees: "preregionale" }', "data-m-sexe", ".dev-ouvert",
                  '<a href="#preregionale" data-vue="preregionale">Phase 2</a>', 'sousVues("montees")'):
        assert texte in page, texte
    v2 = (racine / "v2" / "77" / "index.html").read_text(encoding="utf-8")
    assert "function montees(d)" in v2 and 'h.startsWith("montees")' in v2 and "data-ms" in v2
    assert '["montees", "Montées", "77/#montees"]' in (racine / "v2" / "commun.js").read_text(encoding="utf-8")


def test_points_parties_et_prochain_match_de_chaque_equipe():
    """06/12/2026 : « le quotient de Bois-le-Roi 3 » : points-parties et prochain match de chaque équipe des poules du 77."""
    from datetime import date as d
    from ttvaires import montees
    def eq(n):
        return {"name": n}
    rs = [{"id": 1, "date": "2026-12-04T00:00:00", "homeOpponent": {"team": eq("A 1")}, "awayOpponent": {"team": eq("B 1")}},
          {"id": 2, "date": "2026-12-11T00:00:00", "homeOpponent": {"team": eq("B 1")}, "awayOpponent": {"team": eq("A 1")}},
          {"id": 3, "date": "2026-12-18T00:00:00", "homeOpponent": {"team": eq("A 1")}, "awayOpponent": {"team": eq("C 1")}}]
    p = montees.prochains(rs, {1: {}}, d(2026, 12, 6))
    assert p == {"B 1": {"contre": "A 1", "date": "2026-12-11", "dom": True}, "A 1": {"contre": "B 1", "date": "2026-12-11", "dom": False},
                 "C 1": {"contre": "A 1", "date": "2026-12-18", "dom": False}}


def test_regles_de_la_ligue_en_regionale():
    """06/12/2026 : « combien d'équipes du 77 descendent de R3 » : en régionale (ligue d'Île-de-France), le 7e et le 8e
    descendent (dans une poule de 7, le 7e) ; en PN messieurs, le 1er et le 2e montent ; le comité 77 garde ses règles."""
    from ttvaires import montees
    assert montees.places("R3", False, 8) == (1, 2) and montees.places("R3", False, 7) == (1, 1)
    assert montees.places("PN", False, 8) == (2, 2) and montees.places("PN", True, 8) == (1, 2)
    assert montees.places("D2", False, 8) == montees.places("PR", False, 8) == montees.places("N1", False, 8) == (1, 1)
    # nationale 2 et 3 messieurs : le 7e et le 8e descendent (règlements fédéraux II.402, II.403)
    assert montees.places("N3", False, 8) == montees.places("N2", False, 8) == (1, 2) and montees.places("N3", True, 8) == (1, 1)
    # R3 après 6 journées : la 7e (8 pts) ne peut plus rattraper la 5e (12) mais peut encore passer la 6e (10) ;
    # la 8e (4) est sûre de finir 7e ou 8e ; la 6e peut encore finir 7e
    dv = montees.devenirs(_lignes([18, 15, 14, 13, 12, 10, 8, 4]), True, 1, 2)
    assert (dv["E5"], dv["E6"], dv["E7"], dv["E8"]) == ("maintien", "risque", "risque", "descend")
    # La 7e et la 8e ne peuvent plus rattraper la 6e : toutes deux descendent ; la 6e est sûre de rester devant elles
    dv = montees.devenirs(_lignes([20, 18, 17, 16, 15, 14, 6, 5]), True, 1, 2)
    assert (dv["E6"], dv["E7"], dv["E8"]) == ("maintien", "descend", "descend")
    # PN messieurs : la 2e monte aussi
    dv = montees.devenirs(_lignes([20, 18, 12, 11, 11, 10, 9, 6]), True, 2, 2)
    assert (dv["E1"], dv["E2"], dv["E3"]) == ("monte", "monte", "maintien")
    # Comité 77 : inchangé (le dernier descend, l'avant-dernier n'est pas sûr)
    assert montees.devenirs(_lignes([18, 15, 12, 11, 11, 10, 9, 6])) == montees.devenirs(_lignes([18, 15, 12, 11, 11, 10, 9, 6]), True, 1, 1)


def test_classement_complet_des_poules_publie():
    """06/12/2026 : chaque équipe d'une poule, du 77 ou non, a son rang, ses points et ses points-parties."""
    from pathlib import Path
    from ttvaires import departement
    poule = {"id": 5, "division": "Régionale 3", "niveau": "R3", "feminin": False, "nom": "2",
             "equipes": [{"nom": "UN 1", "club": "08770001"}, {"nom": "DEUX 1", "club": None}]}
    devenirs = {(5, "UN 1"): {"rang": 1, "points": 9, "pg": 30, "pp": 12, "devenir": "monte", "club": "08770001"},
                (5, "DEUX 1"): {"rang": 2, "points": 3, "devenir": "maintien", "club": "08950002"},
                (5, "TROIS 1"): {"rang": 3, "points": 1, "devenir": "descend", "club": "08910003"}}   # vue seulement au classement
    (p,) = departement.lignes_des_poules([poule], devenirs, {5: []}, "08770250", {"08770001": {"equipes": []}})
    lignes = {e["nom"]: e for e in p["equipes"]}
    assert lignes["UN 1"]["rang"] == 1 and lignes["UN 1"]["dans_le_77"] and lignes["UN 1"]["pg"] == 30
    # 12/12/2026 : le club (équipes d'Île-de-France en N3) vient du classement quand la rencontre ne le donne pas
    assert lignes["DEUX 1"]["club"] == "08950002" and not lignes["DEUX 1"]["dans_le_77"]
    assert lignes["TROIS 1"]["club"] == "08910003" and lignes["TROIS 1"]["devenir"] == "descend"


def test_resultats_des_rencontres_de_chaque_poule():
    """06/12/2026 : arbre des descentes de R3 : les égalités se départagent d'abord par les rencontres entre les équipes."""
    from ttvaires import montees
    def eq(n):
        return {"team": {"name": n}}
    rs = [{"id": 2, "date": "2026-11-20T00:00:00", "homeOpponent": eq("B 1"), "awayOpponent": eq("A 1")},
          {"id": 1, "date": "2026-11-13T00:00:00", "homeOpponent": eq("A 1"), "awayOpponent": eq("B 1")},
          {"id": 3, "date": "2026-12-11T00:00:00", "homeOpponent": eq("A 1"), "awayOpponent": eq("C 1")}]
    detail = {1: {"homeOpponent": eq("A 1"), "awayOpponent": eq("B 1"), "homeGamePoints": 22, "awayGamePoints": 20,
                  "homePoints": 3, "awayPoints": 1},
              2: {"homeOpponent": eq("B 1"), "awayOpponent": eq("A 1"), "homeGamePoints": 21, "awayGamePoints": 21,
                  "homePoints": 2, "awayPoints": 2}}
    assert montees.resultats(rs, detail) == [["2026-11-13", "A 1", "B 1", 22, 20, 3, 1], ["2026-11-20", "B 1", "A 1", 21, 21, 2, 2]]
    source = (Path(__file__).resolve().parent.parent / "ttvaires" / "departement.py").read_text(encoding="utf-8")
    assert '"resultats": resultats_poules.get(p["id"], [])' in source


def _calendrier(noms, joues_jusqua):
    """Rencontres d'une poule de 7 équipes (méthode du cercle, une exempte par journée) et résultats connus jusqu'à la
    journée joues_jusqua : ({id: rencontre}, {id: détail})."""
    eqs = list(noms) + [None]
    rencontres, detail, i = [], {}, 0
    for j in range(len(eqs) - 1):
        for k in range(len(eqs) // 2):
            a, b = eqs[k], eqs[-1 - k]
            i += 1
            r = {"id": i, "date": f"2026-{10 + j // 4:02d}-{1 + 7 * (j % 4):02d}T00:00:00",
                 "homeOpponent": {"team": {"name": a}} if a else {}, "awayOpponent": {"team": {"name": b}} if b else {}}
            rencontres.append(r)
            if a and b and j < joues_jusqua:
                detail[i] = r
        eqs = [eqs[0], eqs[-1]] + eqs[1:-1]
    return rencontres, detail


def test_poule_de_7_matchs_restants_d_apres_le_calendrier():
    """07/12/2026 (remarque de Jarvis) : à 7 équipes, 7 journées mais 6 rencontres par équipe ; l'exemption n'est pas une
    rencontre (3 points sûrs au comité 77). Poule finie : 21 rencontres jouées, plus rien à jouer, classement définitif."""
    from ttvaires import montees, preregionale
    noms = [f"E{i}" for i in range(1, 8)]
    rencontres, detail = _calendrier(noms, 7)
    assert len(detail) == 21
    lignes = [{"libelle": n, "rang": i, "points": 20 - 2 * i, "joues": 6, "exempt": 1} for i, n in enumerate(noms, 1)]
    restes = montees.a_jouer(lignes, rencontres, detail, cd77=True)
    assert set(restes.values()) == {(0, 0)}
    dv = montees.devenirs(lignes, True, 1, 1, restes)
    assert dv["E1"] == "monte" and dv["E7"] == "descend" and dv["E6"] == "risque" and dv["E2"] == "maintien"
    st = preregionale.statuts({"niveau": "PR", "equipes": [{**l, "nom": l["libelle"]} for l in lignes]},
                              {n: r for n, r in restes.items()})
    assert st["E7"] == "descend" and st["E1"] == "monte"
    # Après 6 journées : chacune a une rencontre à jouer, sauf l'exempte de la dernière journée (3 points sûrs)
    rencontres, detail = _calendrier(noms, 6)
    exempte_j7 = next(e for r in rencontres[-4:] for e in [r["homeOpponent"], r["awayOpponent"]]
                      if (r["homeOpponent"] == {}) != (r["awayOpponent"] == {}) and e)["team"]["name"]
    lignes = [{"libelle": n, "rang": i, "points": 10, "joues": 6 if n == exempte_j7 else 5,
               "exempt": 0 if n == exempte_j7 else 1} for i, n in enumerate(noms, 1)]
    restes = montees.a_jouer(lignes, rencontres, detail, cd77=True)
    assert restes[exempte_j7] == (0, 3) and all(restes[n] == (1, 0) for n in noms if n != exempte_j7)
    # Hors comité 77 : l'exemption ne rapporte rien
    assert montees.a_jouer(lignes, rencontres, detail)[exempte_j7] == (0, 0)


def test_regionale_7e_assure_n_est_pas_une_descente_confirmee():
    """07/12/2026 (remarque de Jarvis) : en régionale, une équipe sûre de finir 7e ou 8e peut encore être maintenue par
    la ligue (meilleurs 7es, selon les descentes de N3) ; la dernière, jamais."""
    from ttvaires import montees
    dv = montees.devenirs(_lignes([20, 18, 17, 16, 15, 14, 6, 5]), True, 1, 2, maintien_ligue=True)
    assert (dv["E6"], dv["E7"], dv["E8"]) == ("maintien", "relegable", "relegable")   # 7e ou 8e : pas encore départagées
    dv = montees.devenirs(_lignes([20, 18, 17, 16, 15, 14, 9, 3]), True, 1, 2, maintien_ligue=True)
    assert (dv["E7"], dv["E8"]) == ("relegable", "descend")                           # la 8e est sûre d'être dernière
    dv = montees.devenirs(_lignes([21, 18, 15, 14, 12, 11, 10, 8], joues=7), True, 1, 2, maintien_ligue=True)
    # phase finie : 7e acquise (la ligue peut la maintenir), 6e pas sûre (des 6es peuvent descendre en plus)
    assert (dv["E6"], dv["E7"], dv["E8"]) == ("risque", "relegable", "descend")
    from ttvaires import images
    assert "relegable" in images.DEVENIRS_COULEURS and "relegable" in montees.DEVENIRS
