"""R3 : descentes des équipes du 77 et montée de Vaires 4 en D1 (12/12/2026, ttvaires/suivi_r3.py). Équipes fictives."""

import json
from datetime import date
from pathlib import Path

from ttvaires import suivi_r3

RACINE = Path(__file__).resolve().parent.parent
NOMS = ["ALPHA 1", "BRAVO 2", "CHARLIE 3", "DELTA 4", "ECHO 5", "FOXTROT 6", "GOLF 7", "HOTEL 8"]
NB = {"PR": 4, "D1": 6, "D2": 6}


def _tours(noms):
    """Journées d'une poule (méthode du cercle) : [[(reçoit, se déplace), ...], ...]."""
    n, res = list(noms), []
    for _ in range(len(n) - 1):
        res.append([(n[i], n[-1 - i]) for i in range(len(n) // 2)])
        n = [n[0], n[-1]] + n[1:-1]
    return res


def _poule(nom="5", issues=None, jouees=6, du_77=("GOLF 7",), niveau="R3", noms=NOMS, vaires=()):
    """Poule de 8 : la meilleure équipe (ordre de NOMS) gagne 26-16, sauf `issues` ({paire: "1", "N" ou "2"}) ; les
    journées après `jouees` sont à jouer."""
    issues = issues or {}
    tours = _tours(noms)
    pts, joues, pg, pp = ({x: 0 for x in noms} for _ in range(4))
    resultats = []
    for k, t in enumerate(tours[:jouees]):
        for a, b in t:
            o = issues.get(frozenset((a, b)), "1" if noms.index(a) < noms.index(b) else "2")
            sc = {"1": (26, 16), "N": (21, 21), "2": (16, 26)}[o]
            pa, pb = suivi_r3.POINTS[o]
            pts[a] += pa
            pts[b] += pb
            for x, pour, contre in ((a, *sc), (b, sc[1], sc[0])):
                joues[x] += 1
                pg[x] += pour
                pp[x] += contre
            resultats.append([f"2026-10-{k + 1:02d}", a, b, sc[0], sc[1], pa, pb])
    prochain = {}
    for a, b in (tours[jouees] if jouees < len(tours) else []):
        prochain[a] = {"contre": b, "date": "2026-12-12", "dom": True}
        prochain[b] = {"contre": a, "date": "2026-12-12", "dom": False}
    ordre = sorted(noms, key=lambda x: (-pts[x], noms.index(x)))
    eqs = [{"nom": x, "rang": ordre.index(x) + 1, "points": pts[x], "joues": joues[x], "pg": pg[x], "pp": pp[x],
            "dans_le_77": x in du_77, "vaires": x in vaires, "devenir": "risque", "prochain": prochain.get(x)} for x in noms]
    return {"id": int(nom) if nom.isdigit() else 99, "nom": nom, "niveau": niveau, "feminin": False, "equipes": eqs,
            "resultats": resultats}


def test_places_en_plus_pour_les_2es_de_d2():
    """4 poules de PR, 6 de D1 et de D2 : 4 − m meilleurs 2es montent avec m descentes du 77 de R3, aucun dès 4."""
    assert [suivi_r3.places_en_plus(m, NB) for m in range(6)] == [4, 3, 2, 1, 0, 0]
    assert [suivi_r3.seuil_descentes(k, NB) for k in (1, 2, 3, 4, 5)] == [3, 2, 1, 0, -1]


def test_fins_de_poule_et_ce_qu_il_faut_a_chaque_equipe():
    """GOLF 7 (77) a battu ECHO 5 : à égalité, la rencontre entre elles compte d'abord. Égalité à trois dont le
    départage dépend du score d'une rencontre à venir : « égalité à départager »."""
    p = _poule(issues={frozenset(("ECHO 5", "GOLF 7")): "1"})
    rangs = {e["nom"]: (e["rang"], e["points"]) for e in p["equipes"]}
    assert rangs["FOXTROT 6"] == (5, 10) and rangs["GOLF 7"] == (6, 10) and rangs["ECHO 5"] == (7, 8)
    fins = suivi_r3.fins_de_poule(p)
    assert len(fins[0]) == 4 and len(fins[1]) == 3 ** 4
    assert suivi_r3.conditions("GOLF 7", p, fins) == [
        ("Victoire", "sauvée"), ("Nul", "sauvée"),
        ("Défaite", "sauvée si ECHO 5 ne gagne pas contre FOXTROT 6, sinon égalité à départager")]
    assert suivi_r3.conditions("FOXTROT 6", p, fins)[2] == (
        "Défaite", "égalité à départager si DELTA 4 bat GOLF 7 ; descend si DELTA 4 ne gagne pas contre GOLF 7")
    assert suivi_r3.conditions("ECHO 5", p, fins)[1:] == [("Nul", "descend"), ("Défaite", "descend")]
    # Sans cette victoire, GOLF 7 descend quoi qu'il arrive
    p = _poule()
    fins = suivi_r3.fins_de_poule(p)
    assert {v["GOLF 7"] for v in fins[1].values()} == {"descend"}


def test_departage_par_les_rencontres_entre_equipes():
    renc = [("A", "B", 3, 1, 26, 16), ("B", "C", 3, 1, 22, 20), ("C", "A", 3, 1, 30, 12)]
    # trois à égalité, 4 points chacune entre elles : quotient des points-parties de ces rencontres
    assert suivi_r3.rangs({"A": 10, "B": 10, "C": 10}, renc) == {"C": (1, 1), "A": (2, 2), "B": (3, 3)}
    # deux à égalité : la rencontre entre elles suffit, même sans son score (rencontre à venir simulée)
    assert suivi_r3.rangs({"A": 9, "B": 9, "C": 12}, [("A", "B", 3, 1, None, None)]) == {"C": (1, 1), "A": (2, 2), "B": (3, 3)}
    # trois à égalité, 4 points chacune, une rencontre sans score : égalité qu'on ne sait pas départager
    renc = [("A", "B", 3, 1, None, None), ("B", "C", 3, 1, 22, 20), ("C", "A", 3, 1, 30, 12)]
    assert suivi_r3.rangs({"A": 10, "B": 10, "C": 10, "D": 4}, renc) == {"A": (1, 3), "B": (1, 3), "C": (1, 3), "D": (4, 4)}


def _donnees(golf_bat_echo=True, d2_vaires_points=19):
    r3_jeu = _poule("5", issues={frozenset(("ECHO 5", "GOLF 7")): "1"} if golf_bat_echo else None)
    finies = [_poule(str(n), jouees=7, du_77=("HOTEL 8",)) for n in (6, 9, 15)]       # 8es du 77 : 3 descentes sûres
    sauvee = _poule("1", jouees=7, du_77=("CHARLIE 3",))
    d2 = []
    for i in range(6):
        p = _poule(str(i + 1), jouees=7, du_77=NOMS, niveau="D2", vaires=("BRAVO 2",) if i == 5 else ())
        deux = next(e for e in p["equipes"] if e["rang"] == 2)
        deux["points"] = d2_vaires_points if i == 5 else 18 - (i % 3)
        d2.append(p)
    return [r3_jeu, *finies, sauvee, *d2]


def test_verdict_de_l_equipe_de_vaires():
    d = suivi_r3.analyser(_donnees(), NB, "2026-12-12T19:30", "2026-2027", 1)
    assert [e["court"] for e in d["sures"]] == ["HOTEL 8"] * 3
    assert [e["court"] for e in d["en_jeu"]] == ["GOLF 7"]
    assert d["deuxiemes"][0]["vaires"] and d["deuxiemes"][0]["seuil"] == 3
    v = d["verdicts"][0]
    assert v["etat"] == "attente" and v["seuil"] == 3 and v["equipe"] == "BRAVO 2"
    assert "pas plus de 3 descentes" in v["texte"] and "il faut que GOLF 7 se sauve." in v["texte"]
    assert suivi_r3.resume(d) == ("BRAVO 2 : en attente des résultats de R3 · R3 du 77 : 3 descente(s) sûre(s), 1 en jeu "
                                  "(GOLF 7)")
    texte = suivi_r3.texte(d)
    assert "R3 poule 5 : GOLF 7 6e, 10 pts en 6 : en jeu" in texte and "Défaite : sauvée si ECHO 5" in texte
    # GOLF 7 sans sa victoire sur ECHO 5 : 4 descentes sûres, la meilleure 2e ne monte pas
    d = suivi_r3.analyser(_donnees(golf_bat_echo=False), NB)
    assert len(d["sures"]) == 4 and not d["en_jeu"] and d["verdicts"][0]["etat"] == "non"
    # 2e de D2 classée 5e parmi les 2es : jamais
    d = suivi_r3.analyser(_donnees(d2_vaires_points=10), NB)
    assert d["verdicts"][0]["etat"] == "non" and d["verdicts"][0]["seuil"] == -1


def test_verdict_monte_si_assez_peu_de_descentes():
    donnees = [p for p in _donnees() if p["nom"] not in ("6", "9") or p["niveau"] != "R3"]
    d = suivi_r3.analyser(donnees, NB)
    assert len(d["sures"]) == 1 and len(d["en_jeu"]) == 1 and d["verdicts"][0]["etat"] == "monte"


def test_reserve_si_une_equipe_du_77_est_6e():
    """12/12/2026 : avec 5 descentes de N3 en PN ou plus, la ligue fait descendre les moins bons 6es de R3 ; une équipe du
    77 classée 6e peut alors coûter la place du meilleur 2e de D2."""
    r3 = [_poule(str(n), jouees=7, du_77=("HOTEL 8",)) for n in (6, 9, 15)]
    r3.append(_poule("16", jouees=7, du_77=("FOXTROT 6",)))
    d2 = [p for p in _donnees() if p["niveau"] == "D2"]
    d = suivi_r3.analyser(r3 + d2, NB)
    v = d["verdicts"][0]
    assert len(d["sures"]) == 3 and not d["en_jeu"] and v["etat"] == "reserve"
    assert "FOXTROT 6 (6e) pourrait en être" in v["texte"]
    assert suivi_r3.resume(d).startswith("BRAVO 2 : monte en D1, sauf ajustement de la ligue")
    # Une descente de marge : pas de réserve
    d = suivi_r3.analyser([r3[0], r3[3]] + d2, NB)
    assert d["verdicts"][0]["etat"] == "monte"


def test_image_pour_telephone(tmp_path):
    from ttvaires import images
    d = suivi_r3.analyser(_donnees(), NB, "2026-12-12T19:30", "2026-2027", 1)
    (chemin, titre), = images.image_r3(d, tmp_path)
    assert chemin.name == "r3_montee_d1.png" and chemin.stat().st_size > 10_000
    assert titre == "R3 : descentes du 77 et montée de BRAVO 2"


class _Client:
    """API de la FFTT : une poule de D1 de deux équipes (une rencontre jouée) ; la poule 100 ne doit pas être lue."""
    def __init__(self):
        self.demandes = []

    def get(self, chemin, ttl=None, entetes=None, valide=None, perime_si_erreur=False):
        self.demandes.append(chemin)
        eq = [{"name": n, "clubs": [{"identifier": c, "id": 1, "name": n}]} for n, c in (("UN 1", "08770001"), ("DEUX 1", "08770002"))]
        r = {"id": 7, "date": "2026-09-26T00:00:00", "day": {"position": 1}, "homeOpponent": {"team": eq[0]},
             "awayOpponent": {"team": eq[1]}, "division": {"name": "DEP 1 Ph1", "contest": {"name": "x"}},
             "homePoints": 3, "awayPoints": 1, "homeGamePoints": 30, "awayGamePoints": 12}
        if "/sport_matches?" in chemin:
            return json.dumps({"@context": "x", "hydra:member": [r]})
        if "/pools/" in chemin:
            return json.dumps({"@context": "x", "poolOpponents": [{"opponent": {"team": t}} for t in eq]})
        return json.dumps({"@context": "x", **r})

    def get_plusieurs(self, chemins, ttl=None, message=None, **options):
        return {c: self.get(c) for c in chemins}

    def oublier(self, chemin):
        pass


def test_seulement_quelques_poules_relues():
    """Choix « R3 » : seules les poules demandées sont lues ; la division la plus basse reste celle de toutes les poules
    (la D1 a donc une division en dessous : son dernier descend)."""
    from ttvaires import departement, montees
    poules = {100: {"id": 100, "division": "Pré-régionale", "niveau": "PR", "feminin": False, "nom": "1", "equipes": []},
              200: {"id": 200, "division": "Départementale 1", "niveau": "D1", "feminin": False, "nom": "1", "equipes": []},
              300: {"id": 300, "division": "Départementale 2", "niveau": "D2", "feminin": False, "nom": "1", "equipes": []}}
    client = _Client()
    res = montees.analyser(client, poules, departement.rang_niveau, date(2026, 12, 12), {}, seulement={200})
    assert set(res) == {(200, "UN 1"), (200, "DEUX 1")}
    assert res[(200, "DEUX 1")]["devenir"] == "descend"
    assert not any(c.endswith(("/pools/100", "/pools/300")) or "=100&" in c or "=300&" in c for c in client.demandes)
    assert suivi_r3.a_suivre({"id": 1, "niveau": "R3", "feminin": False, "equipes": [{"club": "08770001"}]}, {"08770001": {}})
    assert not suivi_r3.a_suivre({"id": 1, "niveau": "R3", "feminin": False, "equipes": [{"club": "08950001"}]}, {"08770001": {}})
    assert suivi_r3.a_suivre({"id": 2, "niveau": "D2", "feminin": False, "equipes": []}, {})
    assert not suivi_r3.a_suivre({"id": 3, "niveau": "D2", "feminin": True, "equipes": []}, {})


def test_choix_de_la_mise_a_jour():
    """Menu de la mise à jour (accueil du site et GitHub), journal, image rangée avec la phase 2 ; « Clubs du 77 » et
    « Tout » refont l'image avec leurs données."""
    workflow = (RACINE / ".github/workflows/mise-a-jour.yml").read_text(encoding="utf-8")
    assert "departement, r3, publication]" in workflow and "|departement|r3) ARGS=\"--$CHOIX\"" in workflow
    assert '<option value="r3">' in (RACINE / "ttvaires/gabarit_accueil.html").read_text(encoding="utf-8")
    from ttvaires import journal, publier
    from ttvaires.__main__ import CHOIX_EN_LIGNE
    assert journal.TYPES["r3"] == "R3 et montée de Vaires 4" and "r3" in CHOIX_EN_LIGNE
    assert publier.GROUPES_A_PART["r3_"] == "pré-régionale"
    source = (RACINE / "ttvaires/__main__.py").read_text(encoding="utf-8")
    assert 'page_r3(c, club, ctx, relire=not args.departement)' in source


def test_lecture_rapide(monkeypatch):
    """recuperer : clubs et poules du 77 (cache de la page Clubs du 77), puis seulement les poules à suivre."""
    from ttvaires import departement, montees
    poules = {1: {"id": 1, "division": "R3", "niveau": "R3", "feminin": False, "nom": "5",
                  "equipes": [{"nom": "GOLF 7", "club": "08770007"}, {"nom": "ALPHA 1", "club": "08950001"}]},
              2: {"id": 2, "division": "R3", "niveau": "R3", "feminin": False, "nom": "6",
                  "equipes": [{"nom": "ALPHA 1", "club": "08950001"}]},
              3: {"id": 3, "division": "D2", "niveau": "D2", "feminin": False, "nom": "1", "equipes": []},
              4: {"id": 4, "division": "D1", "niveau": "D1", "feminin": False, "nom": "1", "equipes": []}}
    vu = {}
    monkeypatch.setattr(departement, "clubs_du_departement", lambda client, debut: {"08770007": {"id": 7, "nom": "GOLF"}})
    monkeypatch.setattr(departement, "equipes_et_poules", lambda client, clubs, debut, fin: ({}, poules))

    def analyser(client, ps, rang_niveau, aujourdhui, resultats_poules, seulement=None):
        vu["seulement"] = seulement
        resultats_poules[1] = []
        return {(1, "GOLF 7"): {"rang": 8, "points": 7, "joues": 7, "devenir": "descend"},
                (1, "ALPHA 1"): {"rang": 1, "points": 21, "joues": 7, "devenir": "monte"}}
    monkeypatch.setattr(montees, "analyser", analyser)
    d = suivi_r3.recuperer(None, "08770250", date(2026, 12, 12))
    assert vu["seulement"] == {1, 3}
    assert d["nb_poules"] == {"PR": 0, "D1": 1, "D2": 1} and [e["court"] for e in d["sures"]] == ["GOLF 7"]
    assert d["saison"] == "2026-2027" and d["phase"] == 1
    # Mise à jour du jour : pas de date (ctx.aujourdhui vaut None), comme dans le workflow
    assert suivi_r3.recuperer(None, "08770250", None)["sures"]
