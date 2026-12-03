from ttvaires.brulage import analyse_rencontre, enrichir, equipe_max


def _joueur(jid, points, **extra):
    return {"id": jid, "nom": jid, "prenom": "", "points": points, **extra}


def _club(joueurs, equipes):
    """equipes : {numero: [(journee, date, [ids]), ...]} (championnat masculin)."""
    return {
        "numero": "08770000",
        "nom": "CLUB TEST",
        "joueurs": joueurs,
        "equipes": [
            {
                "libelle": f"CLUB {n}",
                "numero": n,
                "championnat": "M",
                "compositions": [{"journee": j, "date": d, "joueurs": ids} for j, d, ids in compos],
            }
            for n, compos in equipes.items()
        ],
    }


def _parts(*numeros):
    return [{"numero": n} for n in numeros]


def test_equipe_max_est_le_deuxieme_plus_petit_numero():
    assert equipe_max(_parts()) is None
    assert equipe_max(_parts(16)) is None
    assert equipe_max(_parts(16, 18)) == 18
    assert equipe_max(_parts(18, 16)) == 18
    assert equipe_max(_parts(1, 1)) == 1
    assert equipe_max(_parts(5, 1, 3)) == 3


def test_brule_apres_deux_matchs_en_equipes_plus_fortes():
    club = _club(
        [_joueur("A", 1500)],
        {16: [(1, "2026-09-25", ["A"])], 17: [(2, "2026-10-02", ["A"])], 18: []},
    )
    a18 = analyse_rencontre(club, "M", 18, 3, "2026-10-09")
    assert [b["id"] for b in a18["brules"]] == ["A"]
    # En équipe 17, un seul match en équipe plus forte (16) : il peut encore jouer.
    a17 = analyse_rencontre(club, "M", 17, 3, "2026-10-09")
    assert a17["brules"] == []
    assert [h["id"] for h in a17["habitues"]] == ["A"]


def test_seuls_les_matchs_avant_la_rencontre_comptent():
    club = _club(
        [_joueur("A", 1500)],
        {16: [(1, "2026-09-25", ["A"]), (3, "2026-10-09", ["A"])], 18: []},
    )
    # À la J2, A n'a joué qu'une fois en équipe 16 : c'est un renfort possible.
    a = analyse_rencontre(club, "M", 18, 2, "2026-10-02")
    assert a["brules"] == []
    assert [r["id"] for r in a["renforts"]] == ["A"]


def test_regle_j2():
    club = _club(
        [_joueur("A", 1500), _joueur("B", 1400), _joueur("C", 900)],
        {16: [(1, "2026-09-25", ["A", "B"])], 18: [(1, "2026-09-25", ["C"])]},
    )
    a = analyse_rencontre(club, "M", 18, 2, "2026-10-02")
    assert a["regle_j2"] is True
    assert all(r["j1_plus_forte"] for r in a["renforts"])
    # À la J3, la règle ne s'applique plus.
    assert analyse_rencontre(club, "M", 18, 3, "2026-10-09")["regle_j2"] is False


def test_un_seul_match_par_journee():
    club = _club(
        [_joueur("A", 1500)],
        {20: [(3, "2026-10-09", ["A"])], 18: []},
    )
    a = analyse_rencontre(club, "M", 18, 3, "2026-10-10")
    assert a["brules"] == [{"id": "A", "equipes": [20], "raison": "a déjà joué la J3 en équipe 20"}]


def test_non_renouveles_exclus_et_feminin_reserve_aux_filles():
    club = _club(
        [_joueur("A", 1500, renouvele=False), _joueur("B", 800, sexe="F"), _joueur("C", 900, sexe="M")],
        {},
    )
    assert analyse_rencontre(club, "M", 1, 1)["non_alignes"] == ["C", "B"]
    assert analyse_rencontre(club, "F", 1, 1)["non_alignes"] == ["B"]


def test_composition_probable_habitues_puis_equipe_du_dessous():
    joueurs = [_joueur(x, p) for x, p in [("A", 1400), ("B", 1300), ("C", 1200), ("D", 1100), ("E", 1000)]]
    club = _club(
        joueurs,
        {
            17: [(1, "2026-09-25", ["A", "B", "C"])],
            18: [(1, "2026-09-25", ["D", "E"])],
        },
    )
    a = analyse_rencontre(club, "M", 17, 2, "2026-10-02")
    assert a["taille"] == 3
    assert a["probable"] == ["A", "B", "C"]
    # Il manque un joueur en équipe 17 : on complète avec l'équipe du dessous.
    club["equipes"][0]["compositions"][0]["joueurs"] = ["A", "B", "C", "X"]
    a = analyse_rencontre(club, "M", 17, 2, "2026-10-02")
    assert a["probable"] == ["A", "B", "C", "D"]


def test_enrichir_ajoute_analyse_et_composition_alignee():
    club = _club([_joueur("A", 1500)], {18: [(1, "2026-09-25", ["A"])]})
    donnees = {
        "clubs": {club["numero"]: club},
        "equipes": [{
            "libelle": "VAIRES 3",
            "championnat": "M",
            "rencontres": [
                {"journee": 1, "date": "2026-09-25",
                 "adversaire": {"club": club["numero"], "libelle": "CLUB 18"}},
                {"journee": 2, "date": "2026-10-02", "adversaire": None},
            ],
        }],
    }
    enrichir(donnees)
    r1, r2 = donnees["equipes"][0]["rencontres"]
    assert r1["adversaire"]["numero"] == 18
    assert r1["composition_adverse"] == ["A"]
    assert r1["lettres_adverses"] is None and r1["placements"] is None  # feuille sans lettres, rien avant la J1
    assert "analyse" not in r2
    assert club["parcours"]["A"]["M"]["matchs"] == [{"j": 1, "n": 18, "d": "2026-09-25"}]


def test_habitue_passe_en_equipe_plus_forte_reste_un_renfort_possible():
    """Cas réel (Chelles 9, J5) : BESANA joue la J1 en 9 puis la J2 en 3. Pas brûlé pour la 9, il n'est
    pas dans la composition probable (d'autres y ont joué plus souvent) : il doit être un renfort possible."""
    joueurs = [_joueur(x, p) for x, p in [("BESANA", 1066), ("BRIN", 966), ("ROB", 854), ("HEN", 765), ("MOR", 753),
                                         ("SEG", 601), ("X3", 1200)]]
    club = _club(joueurs, {
        3: [(2, "2026-10-02", ["BESANA", "X3"])],
        9: [(1, "2026-09-25", ["BRIN", "ROB", "BESANA", "HEN"]), (2, "2026-10-02", ["HEN", "ROB", "BRIN", "MOR"]),
            (3, "2026-10-16", ["ROB", "HEN", "BRIN", "MOR"]), (4, "2026-11-06", ["MOR", "BRIN", "SEG", "HEN"])],
    })
    a = analyse_rencontre(club, "M", 9, 5, "2026-11-20")
    assert a["probable"] == ["BRIN", "HEN", "ROB", "MOR"]
    # Renforts par points : X3 (seulement en 3) et BESANA (en 3, et 1 fois en 9)
    assert [(r["id"], r["equipes"], r["dans_equipe"]) for r in a["renforts"]] == [("X3", [3], 0), ("BESANA", [3], 1)]
    assert a["autres_habitues"] == ["SEG"]  # aussi aligné en 9, hors composition probable
    # Dans la composition probable, il n'est pas répété dans les renforts
    club["equipes"][1]["compositions"][3]["joueurs"] = ["BESANA", "BRIN", "SEG", "HEN"]
    club["equipes"][1]["compositions"][2]["joueurs"] = ["BESANA", "HEN", "BRIN", "MOR"]
    a = analyse_rencontre(club, "M", 9, 5, "2026-11-20")
    assert "BESANA" in a["probable"] and [r["id"] for r in a["renforts"]] == ["X3"]


def test_joueurs_des_equipes_plus_faibles_qui_peuvent_monter():
    joueurs = [_joueur(x, p) for x, p in [("FORT10", 1100), ("A", 900), ("B", 850), ("C", 800), ("D", 750), ("PETIT10", 600)]]
    club = _club(joueurs, {9: [(1, "2026-09-25", ["A", "B", "C", "D"])], 10: [(1, "2026-09-25", ["FORT10", "PETIT10"])]})
    a = analyse_rencontre(club, "M", 9, 2, "2026-10-02")
    assert a["probable"] == ["A", "B", "C", "D"]
    # Hors composition probable, les joueurs de la 10 peuvent monter en 9 : listés par points
    assert [(m["id"], m["equipes"]) for m in a["montees"]] == [("FORT10", [10]), ("PETIT10", [10])]


def test_autres_rencontres_de_la_poule_prochain_match_de_chaque_equipe():
    """03/12/2026 (question d'un joueur de Vaires 4 : l'équipe rencontrée en J2 peut-elle renforcer pour son prochain
    match ?) : les autres rencontres de la poule à venir, la prochaine de chaque équipe seulement, avec l'analyse de
    brûlage des deux équipes (renfort possible : un joueur de l'équipe 1 qui n'a joué qu'une fois plus haut)."""
    from ttvaires.adversaires import autres_a_venir

    def renc(j, date, dom, ext):
        return {"journee": j, "date": date, "heure": "20:30", "domicile": {"libelle": dom, "club": "08770000", "numero": int(dom[-1])},
                "exterieur": {"libelle": ext, "club": "08779999", "numero": int(ext[-1])}}

    autres = autres_a_venir([renc(7, "2026-12-11", "CLUB 2", "AUTRE 1"), renc(6, "2026-12-04", "CLUB 2", "AUTRE 3"),
                             renc(7, "2026-12-11", "CLUB 3", "AUTRE 2")])
    # CLUB 2 : sa J6 ; sa J7 reste, car c'est la prochaine d'AUTRE 1 ; CLUB 3 : sa J7
    assert [(x["journee"], x["domicile"]["libelle"], x["exterieur"]["libelle"]) for x in autres] == [
        (6, "CLUB 2", "AUTRE 3"), (7, "CLUB 2", "AUTRE 1"), (7, "CLUB 3", "AUTRE 2")]
    assert autres_a_venir([renc(6, "2026-12-04", "CLUB 2", "AUTRE 3"), renc(7, "2026-12-11", "CLUB 2", "AUTRE 3")]) == [
        renc(6, "2026-12-04", "CLUB 2", "AUTRE 3")]  # les deux équipes déjà vues : la J7 n'est pas gardée
    club = _club([_joueur("A", 1500), _joueur("B", 1400), _joueur("C", 1000), _joueur("D", 900)],
                 {1: [(1, "2026-09-25", ["A", "B"])], 2: [(1, "2026-09-25", ["C", "D"]), (2, "2026-10-02", ["C", "D"])]})
    donnees = {"clubs": {"08770000": club}, "equipes": [{"championnat": "M", "rencontres": [], "autres": autres}]}
    enrichir(donnees)
    x = donnees["equipes"][0]["autres"][0]
    assert x["domicile"]["analyse"]["journee"] == 6 and {r["id"] for r in x["domicile"]["analyse"]["renforts"]} == {"A", "B"}
    assert "analyse" not in x["exterieur"]  # club non suivi : pas d'analyse, la page le dit


def test_page_adversaires_montre_les_autres_rencontres_de_la_poule():
    from pathlib import Path

    from ttvaires.demo import donnees_demo

    d = enrichir(donnees_demo())
    assert all(e["autres"] for e in d["equipes"]) and all("analyse" in e["autres"][0]["domicile"] for e in d["equipes"])
    gabarit = (Path(__file__).resolve().parent.parent / "ttvaires/gabarit.html").read_text(encoding="utf-8")
    assert "${carteAutres(e)}${puces}" in gabarit  # carte « Prochaine journée de la poule » de chaque équipe
    assert "+ blocProchaine(e, r);" in gabarit  # fiche d'un adversaire déjà rencontré : sa prochaine rencontre
    assert "Sa prochaine rencontre : J${x.journee}" in gabarit and "Prochaine journée de la poule : J${j}" in gabarit


def test_paris_brule_a_trois_matchs_et_prochaine_journee_de_la_poule():
    """03/12/2026 : à Paris, brûlé à 3 matchs en équipes plus fortes (règlement de la ligue, article 12) ; analyse des
    rencontres de Vaires à venir et des autres rencontres de la poule, avec les compositions de ce championnat."""
    from datetime import date

    from ttvaires import paris
    from ttvaires.brulage import SEUILS, analyser_championnat

    j = lambda i, pts: {"id": i, "nom": i, "prenom": "", "points": pts, "renouvele": True}
    compo = lambda jn, d, ids: {"journee": jn, "date": d, "joueurs": ids}
    neuilly = {"nom": "NEUILLY S/MARNE TT", "joueurs": [j("X", 1500), j("Y", 1450), j("Z", 1200), j("W", 1100)], "equipes": [],
               "equipes_champ": [
                   {"libelle": "NEUILLY S/MARNE TT 1", "numero": 1, "championnat": "M",
                    "compositions": [compo(1, "2026-11-27", ["X", "Y"]), compo(2, "2026-12-01", ["X", "Y"]), compo(3, "2026-12-02", ["X"])]},
                   {"libelle": "NEUILLY S/MARNE TT 2", "numero": 2, "championnat": "M", "compositions": [compo(1, "2026-11-27", ["Z", "W"])]}]}
    d = analyser_championnat(paris.avec_resultats(paris.donnees({"clubs": {"08930928": neuilly}}), None), SEUILS["paris"],
                             date(2026, 12, 3))
    v1 = next(e for e in d["equipes"] if e["id"] == "v1")
    j7 = next(r for r in v1["rencontres"] if r["journee"] == 7)  # Vaires 1 – Neuilly 2, le 04/06/2027
    a = j7["analyse"]
    reperes = {x["nom"]: x["id"] for x in d["clubs"]["08930928"]["joueurs"]}
    assert a["seuil"] == 3 and [b["id"] for b in a["brules"]] == [reperes["X"]]  # 3 matchs en équipe 1
    assert reperes["Y"] in {r["id"] for r in a["renforts"]}  # 2 matchs en équipe 1 : peut encore renforcer
    assert all(x["date"] >= "2026-12-03" for x in v1["autres"])
    prochaine = next(x for x in v1["autres"] if "NEUILLY S/MARNE TT 2" in (x["domicile"]["libelle"], x["exterieur"]["libelle"]))
    assert prochaine["journee"] == 2 and prochaine["exterieur"]["analyse"]["brules"][0]["raison"].startswith("3 matchs")
    gabarit = paris.GABARIT.read_text(encoding="utf-8")
    assert "${carteAutres(e)}${puces}" in gabarit and "blocProchaine(e, r)" in gabarit and "Brûlés (un seul par groupe de 3)" in gabarit
