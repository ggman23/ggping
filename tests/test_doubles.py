"""Page « Doubles » (12/12/2026) : doubles des équipes de Vaires, paires, joueurs, équipes (données fictives)."""

import json
from datetime import date
from pathlib import Path

from ttvaires import doubles

RACINE = Path(__file__).resolve().parent.parent / "ttvaires"


def _j(lic, nom, prenom, pts):
    return {"licence": lic, "nom": nom, "prenom": prenom, "points": pts, "lettre": None}


A, B, C, E = _j("1", "ALPHA", "Ana", 900), _j("2", "BRAVO", "Bob", 800), _j("3", "CHARLIE", "Cid", 700), _j("4", "DELTA", "Dan", 600)
X, Y = _j("90", "XRAY", "Xav", 1000), _j("91", "YANKEE", "Yan", 950)


def _double(nous, eux, gagne, sets, forfait=False):
    return {"double": True, "nous": nous, "eux": eux, "gagne": gagne, "sets": sets, "forfait": forfait, "abandon": False,
            "non_compte": False, "score": [0, 0]}


def _simple(gagne):
    return {"double": False, "nous": [A], "eux": [X], "gagne": gagne, "sets": [[11, 5]] * 3, "forfait": False}


def _rencontre(jour, equipe, adversaire, doubles_, score, feminine=False, division="D1"):
    return {"journee": 1, "date": jour, "equipe": equipe, "feminine": feminine, "division": "Départementale 1",
            "division_courte": division, "adversaire": adversaire, "domicile": True, "score": score,
            "parties": [_simple(True), *doubles_]}


GAGNE5 = [[11, 9], [9, 11], [11, 8], [8, 11], [11, 7]]   # belle gagnée
GAGNE3 = [[11, 5], [11, 6], [11, 7]]
PERDU3 = [[5, 11], [6, 11], [7, 11]]


def _donnees():
    france = {"rencontres": [
        _rencontre("2026-09-25", "VAIRES 1", "ADV 1", [_double([A, B], [X, Y], True, GAGNE5), _double([C, E], [X, Y], False, PERDU3)], [8, 6]),
        _rencontre("2026-10-02", "VAIRES 1", "ADV 2", [_double([B, A], [X, Y], True, GAGNE3), _double([C, E], [X, Y], True, GAGNE3)], [9, 5]),
        _rencontre("2026-10-09", "VAIRES 1", "ADV 3", [_double([A, C], [X, Y], False, PERDU3), _double([B, E], [X, Y], False, PERDU3)], [5, 9]),
        _rencontre("2026-10-16", "VAIRES 1 F", "ADV F", [_double([A, B], [X], True, [], forfait=True)], [7, 7], feminine=True),
    ]}
    jeunes = {"rencontres": [_rencontre("2026-11-28", "VAIRES 2", "JEUNES ADV", [_double([C, E], [X, Y], True, GAGNE3)], [6, 4],
                                        division="")]}
    jeunes["rencontres"][0]["division"] = "MOINS 13"
    return doubles.donnees_doubles([("france", france), ("jeunes", jeunes)], date(2026, 12, 12))


def test_doubles_extraits_des_feuilles_de_match():
    d = _donnees()
    assert len(d["doubles"]) == 8 and d["championnats"] == ["france", "jeunes"]
    premier = d["doubles"][0]
    assert premier["nous"] == ["1", "2"] and premier["pts"] == [900, 800] and premier["n"] == 1 and premier["nb"] == 2
    assert premier["eux"] == [["Xav XRAY", 1000], ["Yan YANKEE", 950]] and premier["phase"] == 1 and premier["bilan"] == [1, 1]
    assert d["joueurs"]["1"] == {"nom": "ALPHA", "prenom": "Ana", "points": 900}
    # Double gagné par forfait (adversaire seul) : dans la liste, pas dans les statistiques
    assert sum(1 for x in d["doubles"] if x["forfait"]) == 1 and d["stats"]["total"]["j"] == 7
    assert d["libelles"]["jeunes:VAIRES 2"] == ["Vaires 2 (−13)", "V2 −13"] and doubles.libelle("france:VAIRES 1 F") == "Vaires 1 F"


def test_classement_des_paires_des_joueurs_et_des_equipes():
    st = _donnees()["stats"]
    p = st["paires"]
    # A+B : 2 doubles gagnés (dans les deux ordres de la feuille) ; C+E : 3 doubles, 2 gagnés ; les paires d'un seul double après
    assert [x["joueurs"] for x in p[:2]] == [["1", "2"], ["3", "4"]]
    assert (p[0]["j"], p[0]["v"], p[0]["pct"], p[0]["belles"], p[0]["manches"]) == (2, 2, 100, [1, 1], [6, 2])
    assert (p[1]["j"], p[1]["v"], p[1]["equipes"]) == (3, 2, ["france:VAIRES 1", "jeunes:VAIRES 2"])
    assert all(x["j"] == 1 for x in p[2:])
    # Perf : gagné contre une paire qui a plus de points (1950 contre 1300 pour C+E)
    assert p[1]["perfs"] == 2 and p[0]["perfs"] == 2
    j = {x["licence"]: x for x in st["joueurs"]}
    assert (j["1"]["j"], j["1"]["v"], j["1"]["partenaires"], j["1"]["meilleur_partenaire"]) == (3, 2, 2, "2")
    v1 = next(e for e in st["equipes"] if e["cle"] == "france:VAIRES 1")
    assert (v1["j"], v1["v"], v1["par_double"]) == (6, 3, {"1": [2, 3], "2": [1, 3]})
    assert v1["meilleure_paire"] == "1|2" and v1["paires"] == 4
    # Rencontres selon les doubles : 1 sur 2 et gagnée, 2 sur 2 et gagnée, 0 sur 2 et perdue
    assert v1["rencontres"] == {"2-0": [1, 0, 0], "1-1": [1, 0, 0], "0-2": [0, 0, 1]}
    assert [e["cle"] for e in st["equipes"]] == ["france:VAIRES 1", "jeunes:VAIRES 2"]   # forfait seul : pas d'équipe


def test_une_phase_lue_deux_fois_ne_compte_qu_une_fois():
    france = {"rencontres": [_rencontre("2026-09-25", "VAIRES 1", "ADV", [_double([A, B], [X, Y], True, GAGNE3)], [8, 6])]}
    d = doubles.donnees_doubles([("france", france), ("france", france)], date(2027, 1, 20))
    assert len(d["doubles"]) == 1 and d["phase"] == 2 and d["doubles"][0]["phase"] == 1


def test_images_des_doubles(tmp_path):
    from ttvaires import images
    r = images.images_doubles(_donnees(), tmp_path)
    assert [(c.name, t) for c, t in r] == [("doubles_paires.png", "Doubles · meilleures paires"),
                                           ("doubles_joueurs.png", "Doubles · meilleurs joueurs"),
                                           ("doubles_points_club.png", "Points pour le club"),
                                           ("doubles_equipes.png", "Doubles · bilan de chaque équipe")]
    assert images.images_doubles({"stats": {"total": {"j": 0}}}, tmp_path) == []


def test_page_et_branchements():
    from ttvaires import publier, netlify, v2
    from ttvaires.rendu import GABARIT_DOUBLES, generer_html
    page = GABARIT_DOUBLES.read_text(encoding="utf-8")
    for texte in ("__DONNEES_JSON__", 'data-vue="paires"', 'data-vue="joueurs"', 'data-vue="equipes"', 'data-vue="liste"',
                  'id="f-ch"', 'id="f-phase"', 'id="f-eq"', "#seule\\/v(\\d+)(f?)", "function stats(ds)"):
        assert texte in page, texte
    assert publier.PUBLIES["doubles_vaires.html"][0] == "doubles.html" and publier.GROUPES_A_PART["doubles_"] == "doubles"
    assert "doubles_vaires.html" in netlify.ORDRE_CLUB and v2.SOURCES["doubles"] == "doubles.html"
    club = (RACINE / "gabarit_club.html").read_text(encoding="utf-8")
    assert '"rencontres", "doubles", "résultats"' in club and '["doubles_vaires.html", "Doubles"' in club
    commun = (RACINE / "v2" / "commun.js").read_text(encoding="utf-8")
    assert '["doubles", "Doubles et points", "doubles/"]' in commun and '["doubles", "doubles_vaires.html", "Doubles"]' in commun
    assert '"doubles/"' in (RACINE / "v2" / "sw.js").read_text(encoding="utf-8")
    v2page = (RACINE / "v2" / "doubles" / "index.html").read_text(encoding="utf-8")
    assert 'V2.facultatif("doubles")' in v2page and 'V2.sousNav("joueurs", "doubles")' in v2page and "function stats(ds)" in v2page
    main = (RACINE / "__main__.py").read_text(encoding="utf-8")
    assert "def page_doubles(" in main and "if not ctx.archive:" in main


def test_page_generee(tmp_path):
    from ttvaires.rendu import GABARIT_DOUBLES, generer_html
    chemin = generer_html(_donnees(), tmp_path / "doubles_vaires.html", GABARIT_DOUBLES)
    html = Path(chemin).read_text(encoding="utf-8")
    donnees = json.loads(html.split('<script id="donnees" type="application/json">')[1].split("</script>")[0])
    assert len(donnees["doubles"]) == 8 and "__DONNEES_JSON__" not in html


def test_points_pour_le_club():
    """12/12/2026 : victoires en simple + victoires en double ; égalité : pourcentage de victoires ; même rang sinon."""
    from ttvaires.doubles import points_club
    def s(lic, g, cle="france:VAIRES 1"):
        return {"lic": lic, "gagne": g, "cle": cle}
    def d(nous, g):
        return {"nous": nous, "gagne": g, "cle": "france:VAIRES 1"}
    simples = [s("A", True)] * 21 + [s("B", True)] * 3 + [s("B", False)] + [s("C", True)] * 3 + [s("D", True), s("D", False)] * 2
    doubles_ = [d(["A", "B"], True)] * 7 + [d(["C", "D"], False), d(["C", "D"], None)]
    l = {x["licence"]: x for x in points_club(doubles_, simples)}
    assert (l["A"]["points"], l["A"]["simples"], l["A"]["doubles"], l["A"]["j"], l["A"]["pct"], l["A"]["rang"]) == (28, [21, 0], [7, 0], 28, 100, 1)
    assert (l["B"]["points"], l["B"]["j"], l["B"]["rang"]) == (10, 11, 2)
    # C : 3 points en 4 matchs (75 %) devant D : 2 points... et à égalité de points, le meilleur pourcentage d'abord
    assert (l["C"]["points"], l["C"]["j"], l["D"]["points"], l["D"]["j"]) == (3, 4, 2, 5)
    egaux = points_club([], [s("E", True), s("F", True), s("G", True), s("G", False)])
    assert [(x["licence"], x["rang"]) for x in egaux] == [("E", 1), ("F", 1), ("G", 3)]
    st = _donnees()["stats"]["points"]
    assert st[0]["licence"] == "1" and len(_donnees()["simples"]) == 5


def test_arrondi_comme_la_page():
    """12/12/2026 : 1 victoire sur 8 = 12,5 % → 13 % (comme Math.round dans la page), pas 12."""
    from ttvaires.doubles import arrondi, points_club
    assert (arrondi(12.5), arrondi(12.4), arrondi(87.5)) == (13, 12, 88)
    assert points_club([], [{"lic": "A", "gagne": True, "cle": "c"}] + [{"lic": "A", "gagne": False, "cle": "c"}] * 7)[0]["pct"] == 13


def test_championnat_de_paris_additionne():
    """12/12/2026 : « additionne championnat de France et de Paris » : les simples de Paris comptent dans les points pour le
    club (Paris n'a pas de doubles) ; ses équipes ont leur libellé ; le filtre Paris dans les pages."""
    france = {"rencontres": [_rencontre("2026-09-25", "VAIRES 1", "ADV", [_double([A, B], [X, Y], True, GAGNE3)], [8, 6])]}
    paris = {"rencontres": [{**_rencontre("2026-11-27", "VAIRES 2", "PARIS ADV", [], [5, 4], division="PH"), "parties": [_simple(True), _simple(False)]}]}
    d = doubles.donnees_doubles([("france", france), ("paris", paris)], date(2026, 12, 12))
    assert d["championnats"] == ["france", "paris"] and d["libelles"]["paris:VAIRES 2"] == ["Vaires 2 (Paris)", "V2 Paris"]
    a = next(x for x in d["stats"]["points"] if x["licence"] == "1")
    assert (a["points"], a["simples"], a["doubles"], a["equipes"]) == (3, [2, 1], [1, 0], ["france:VAIRES 1", "paris:VAIRES 2"])
    assert doubles.texte_championnats(["france", "paris", "jeunes"]) == "championnat de France, de Paris et des jeunes"
    assert doubles.texte_championnats(["france"]) == "championnat de France"
    for page in (RACINE / "gabarit_doubles.html", RACINE / "v2" / "doubles" / "index.html"):
        html = page.read_text(encoding="utf-8")
        assert "d.ch === ch" in html and "TOUT.some" in html and "paris" in html.lower()
    assert '<option value="paris">Paris</option>' in (RACINE / "gabarit_doubles.html").read_text(encoding="utf-8")
    assert 'autres.get("paris")' in (RACINE / "__main__.py").read_text(encoding="utf-8")
