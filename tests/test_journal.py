"""Journal des mises à jour, page /log/ (03/12/2026). Données fictives."""

import base64
import json
from datetime import datetime
from pathlib import Path

from ttvaires import journal, publier, ressources

MDP_SITE, MDP_LUNDI = "site-de-test", "lundi-de-test"  # mots de passe d'essai, propres aux tests


def partie(date, adversaire, adv_points, victoire, points, competition="Championnat par équipes M"):
    return [date, competition, adversaire, adv_points, victoire, points]


def etat_fictif():
    return {
        "joueurs": {"111": {"nom": "Paul MARTIN", "virtuels": 914.75, "classement": 9, "classement_virtuel": 9, "mensuels": 900,
                            "parties": {"1": partie("2026-11-20", "DURAND Léa", 850, True, 5)}},
                    "222": {"nom": "Nina PETIT", "virtuels": 640, "classement": 6, "classement_virtuel": 6, "mensuels": 630,
                            "parties": {"2": partie("2026-11-20", "LEROY Hugo", 880, False, -1)}}},
        "effectif": {"111": {"nom": "Paul MARTIN", "categorie": "V40", "loisir": False, "points": 900},
                     "222": {"nom": "Nina PETIT", "categorie": "S", "loisir": False, "points": 630}},
        "equipes": {"france:v1": {"nom": "Vaires 1", "libelle": "VAIRES CVTT 1", "championnat": "france", "feminine": False,
                                  "division": "D1", "rang": 2, "points": 12, "nb": 8, "rencontres": {
                                      "5": {"date": "2026-11-20", "heure": "20:45", "adversaire": "CLUB A 1", "domicile": True,
                                            "score": [23, 19], "feuille": "complet"},
                                      "6": {"date": "2026-12-04", "heure": "20:45", "adversaire": "CLUB B 2", "domicile": False,
                                            "score": None, "feuille": None},
                                      "7": {"date": "2026-12-11", "heure": "20:45", "adversaire": "CLUB C 1", "domicile": True,
                                            "score": None, "feuille": None}}}},
        "indivs": {"Critérium|Tour 2 · D2|2026-11-15": {"titre": "Tour 2 · D2", "competition": "Critérium", "date": "2026-11-15",
                                                        "horaire": "9 h", "lieu": "Gymnase", "joueurs": {"111": "Paul MARTIN"},
                                                        "resultats": {}}},
        "site": {"documents": {"Docs|a.pdf": {"rubrique": "Docs", "titre": "Règlement"}},
                 "espaces": {"lundi": {"titre": "Le Marathonien du lundi", "empreinte": "a"},
                             "mardi": {"titre": "Version complète", "empreinte": "b"}},
                 "archives": ["J1"], "affiche": "2026-12-01T07:00", "pages": {"classement_virtuel.html": "2026-12-01T07:00"},
                 "maj": {"fin": "2026-12-01T07:00", "bilans": []},
                 "marathonien": {"soirees": 5, "derniere": "2026-11-30", "matchs": 263}},
    }


def apres_fictif():
    apres = json.loads(json.dumps(etat_fictif()))
    paul = apres["joueurs"]["111"]
    paul["parties"]["3"] = partie("2026-12-02", "MOREAU Tom", 1020, True, 13, "Critérium fédéral")
    paul.update(virtuels=927.75, mensuels=915, classement_virtuel=9)
    del apres["joueurs"]["222"]["parties"]["2"]  # partie retirée (correction)
    apres["joueurs"]["222"]["virtuels"] = 641
    r = apres["equipes"]["france:v1"]["rencontres"]
    r["6"].update(score=[24, 18], feuille="complet")  # J6 à l'extérieur, score [domicile, extérieur] : Vaires perd 18-24
    r["7"]["heure"] = "15:00"
    apres["equipes"]["france:v1"]["rang"] = 1
    apres["indivs"]["Critérium|Tour 2 · D2|2026-11-15"]["resultats"] = {"111": [2, 3, 1]}
    apres["indivs"]["Critérium|Tour 3 · D2|2027-01-10"] = {"titre": "Tour 3 · D2", "competition": "Critérium", "date": "2027-01-10",
                                                           "horaire": "9 h", "lieu": "Salle", "joueurs": {"111": "Paul MARTIN"}, "resultats": {}}
    apres["effectif"]["333"] = {"nom": "Zoé ROUX", "categorie": "C1", "loisir": False, "points": 500}
    del apres["effectif"]["222"]
    s = apres["site"]
    s["documents"]["Docs|b.pdf"] = {"rubrique": "Docs", "titre": "Calendrier"}
    s["espaces"]["lundi"]["empreinte"], s["espaces"]["mardi"]["empreinte"] = "c", "d"
    s["marathonien"] = {"soirees": 6, "derniere": "2026-12-07", "matchs": 320}
    s["archives"].append("J2")
    s["affiche"] = "2026-12-03T07:00"
    s["pages"]["classement_virtuel.html"] = "2026-12-03T07:00"
    s["maj"] = {"fin": "2026-12-03T07:00", "bilans": [{"nom": "classement virtuel", "resume": "tous les résultats sont là"}]}
    return apres


def test_points_des_joueurs_partie_par_partie():
    lignes = journal.diff_joueurs(etat_fictif()["joueurs"], apres_fictif()["joueurs"])
    assert lignes[0] == {"t": "Nina PETIT : 640 → 641 (+1)", "s": 1,
                         "d": ["partie retirée : 20/11 · Championnat par équipes M : défaite contre LEROY Hugo (880) : −1"]}
    assert lignes[1] == {"t": "Paul MARTIN : 914,75 → 927,75 (+13)", "s": 1,
                         "d": ["02/12 · Critérium fédéral : victoire contre MOREAU Tom (1020) : +13",
                               "points mensuels officiels : 900 → 915 (+15)"]}
    sans_partie = apres_fictif()["joueurs"]
    sans_partie["111"]["parties"] = etat_fictif()["joueurs"]["111"]["parties"]
    assert "points recalculés (sans nouvelle partie)" in journal.diff_joueurs(etat_fictif()["joueurs"], sans_partie)[1]["d"]


def test_equipes_scores_dates_feuilles_et_poule():
    (l,) = journal.diff_equipes(etat_fictif()["equipes"], apres_fictif()["equipes"])
    assert l["t"] == "Vaires 1 (France)" and l["s"] == -1
    # J6 à l'extérieur : score [domicile, extérieur] = [24, 18] → Vaires perd 18-24
    assert l["d"] == ["J6 (04/12) : défaite 18-24 contre CLUB B 2 (feuille de match saisie)",
                      "J7 contre CLUB C 1 : 11/12 20:45 → 11/12 15:00", "poule : 2e → 1er sur 8 (12 pts)"]
    # la feuille arrive après le score : une ligne à part
    avant, apres = apres_fictif()["equipes"], apres_fictif()["equipes"]
    avant["france:v1"]["rencontres"]["6"]["feuille"] = "sans_feuille"
    assert journal.diff_equipes(avant, apres)[0]["d"] == ["J6 : feuille de match saisie"]


def test_individuels_effectif_et_site():
    avant, apres = etat_fictif(), apres_fictif()
    indivs = journal.diff_indivs(avant["indivs"], apres["indivs"])
    assert indivs[0] == {"t": "Résultats : Critérium · Tour 2 · D2 (15/11/2026)", "d": ["Paul MARTIN : 2e (3 V – 1 D)"], "s": 0}
    assert indivs[1]["t"] == "Poule publiée : Critérium · Tour 3 · D2 (10/01/2027)" and indivs[1]["d"] == ["Paul MARTIN", "9 h, Salle"]
    assert [l["t"] for l in journal.diff_effectif(avant["effectif"], apres["effectif"])] == [
        "Nouveau licencié : Zoé ROUX (C1, 500 points)", "N'est plus dans l'effectif : Nina PETIT"]
    site = journal.diff_site(avant["site"], apres["site"], ["Onglet « Classement interactif »"])
    assert [l["t"] for l in site] == ["Nouveautés du site", "Document ajouté à l'espace club : Calendrier (Docs)",
                                      "Le Marathonien du lundi : soirée du 07/12/2026 ajoutée", "Archive ajoutée : J2",
                                      "Affiche Top club refaite"]
    assert site[0]["d"] == ["Onglet « Classement interactif »"]


def test_entree_debut_rien_de_nouveau_et_technique():
    debut = journal.entree(None, etat_fictif(), maintenant=datetime(2026, 12, 1, 7, 0))
    assert debut["sections"]["site"][0]["t"] == "Début du journal : état du club enregistré" and not debut["rien"]
    rien = journal.entree(etat_fictif(), etat_fictif(), "publication", "workflow_dispatch", maintenant=datetime(2026, 12, 2, 8, 0))
    assert rien["rien"] and rien["sections"] == {} and rien["id"] == "2026-12-02T08:00:00"
    assert rien["technique"][:2] == ["Type : Publication seule · lancée à la main (téléphone, PC ou GitHub)",
                                     "Rien n'est relu (publication seule) : le site est republié tel quel"]
    e = journal.entree(etat_fictif(), apres_fictif(), "virtuel", "schedule", 754, "https://github.com/x/y/actions/runs/1", ["Nouveauté"])
    assert set(e["sections"]) == {"joueurs", "equipes", "indivs", "effectif", "site"} and not e["rien"]
    assert e["technique"] == ["Type : Classement virtuel · automatique du lundi", "Durée : 12 min 34 s",
                              "Pages refaites : classement_virtuel", "classement virtuel : tous les résultats sont là",
                              "Journal complet sur GitHub : https://github.com/x/y/actions/runs/1"]
    # une source illisible cette fois : l'état précédent est gardé (rien d'annoncé comme disparu)
    lu = apres_fictif()
    lu["joueurs"] = None
    assert journal.fusion(etat_fictif(), lu)["joueurs"] == etat_fictif()["joueurs"]


def test_historique_chiffre_saison_et_page(tmp_path):
    vieux = {"id": "2026-06-20T07:00:00", "date": "2026-06-20T07:00:00", "type": "tout", "sections": {}, "rien": True, "technique": []}
    precedent = {"version": journal.VERSION, "date": vieux["date"], "etat": etat_fictif(), "entrees": [vieux]}
    e = journal.entree(etat_fictif(), apres_fictif(), maintenant=datetime(2026, 12, 3, 7, 5))
    h = journal.ajouter(precedent, e, apres_fictif(), "abc")
    assert h["saison"] == "2026-2027" and [x["id"] for x in h["entrees"]] == ["2026-12-03T07:05:00"]  # saison d'avant : retirée
    journal.publier_journal(tmp_path, h, MDP_LUNDI)
    relu = journal.lire_historique((tmp_path / "log" / "journal.chiffre").read_bytes(), MDP_LUNDI)
    assert relu == json.loads(json.dumps(h)) and journal.lire_historique((tmp_path / "log" / "journal.chiffre").read_bytes(), "autre") is None
    verrou = (tmp_path / "log" / "index.html").read_text(encoding="utf-8")
    assert "Logs des mises à jour" in verrou and ressources.stockage_a_part("lundi") in verrou and "Paul MARTIN" not in verrou
    chiffre = base64.b64decode(verrou.split('<script id="chiffre" type="text/plain">')[1].split("<")[0])
    clair = publier.dechiffrer(chiffre, publier.cle(MDP_LUNDI)).decode("utf-8")
    assert '<meta name="robots" content="noindex, nofollow">' in clair and "Paul MARTIN : 914,75 → 927,75 (+13)" in clair
    assert "cvtt-log-vu" in clair and "__JOURNAL__" not in clair


def _page(site, nom, donnees, autres=None):
    html = '<script id="donnees" type="application/json">' + json.dumps(donnees) + "</script>"
    for ch, d in (autres or {}).items():
        html += f'<script id="donnees-{ch}" type="application/json">' + json.dumps(d) + "</script>"
    c = base64.b64encode(publier.chiffrer(html.encode("utf-8"), publier.cle(MDP_SITE))).decode("ascii")
    (site / nom).write_text(f'<script id="chiffre" type="text/plain">{c}</script>', encoding="utf-8")


def test_etat_du_club_lu_dans_le_site_publie(tmp_path):
    """Les pages du site (chiffrées) : joueurs, effectif, équipes et feuilles, individuels, documents et Marathonien."""
    site, depot = tmp_path / "site", tmp_path / "ressources"
    site.mkdir()
    depot.mkdir()
    _page(site, "classement_virtuel.html", {"joueurs": [{"id": "111", "prenom": "Paul", "nom": "MARTIN", "virtuels": 914.75,
        "classement_virtuel": 9, "parties": [{"id": 1, "date": "2026-11-20", "competition": "Championnat", "adversaire": "DURAND Léa",
                                              "adv_points": 850, "victoire": True, "points": 5}]}]})
    _page(site, "effectif.html", {"joueurs": [{"id": "x", "licence": "111", "prenom": "Paul", "nom": "MARTIN", "classement": 9,
                                               "points_mensuels": 900, "points": 900, "categorie": "V40"}]})
    _page(site, "adversaires.html", {"equipes": [
        {"id": "v1", "nom_court": "Vaires 1", "libelle": "VAIRES CVTT 1", "championnat": "M", "division": "D1",
         "classement": [{"libelle": "VAIRES CVTT 1", "club": journal.CLUB, "rang": 2, "points": 12}, {"libelle": "AUTRE", "rang": 1}],
         "rencontres": [{"journee": 5, "date": "2026-11-20", "heure": "20:45", "adversaire": {"libelle": "CLUB A 1"},
                         "vaires_domicile": True, "score": [23, 19]}]},
        {"id": "v1f", "nom_court": "Vaires 1 F", "libelle": "CVTT VAIRES 1", "championnat": "F", "classement": [],
         "rencontres": [{"journee": 5, "date": "2026-11-21", "adversaire": {"libelle": "CLUB D 1"}, "vaires_domicile": False, "score": None}]}]})
    _page(site, "rencontres.html", {"rencontres": [{"journee": 5, "equipe": "VAIRES 1", "feminine": False, "etat": "complet"}]},
          {"paris": {"rencontres": []}})
    _page(site, "indivs.html", {"poules": [{"competition": "Critérium", "titre": "Tour 2", "date": "2026-11-15", "joueurs": [
        {"licence": "111", "prenom": "Paul", "nom": "MARTIN", "vaires": True}, {"licence": "9", "prenom": "Léa", "nom": "DURAND", "vaires": False}],
        "resultats": {"classement": [{"licence": "111", "rang": 2, "v": 3, "d": 1}, {"licence": "9", "rang": 1, "v": 4, "d": 0}]}}]})
    (site / "etat.json").write_text(json.dumps({"pages": {"classement_virtuel.html": {"date": "2026-12-03T07:00"}},
                                                "images": {"top_club.png": {"date": "2026-12-03T07:00"}}}), encoding="utf-8")
    mardi = ('<script id="sourceData" type="application/json">'
             + json.dumps({"sheets": [{"date": "2026-11-30"}, {"date": "2026-12-07"}], "matches": [{}, {}, {}]}) + "</script>")
    (depot / "espace-mardi.html.scelle").write_bytes(ressources.sceller(mardi.encode("utf-8"), ressources.cle_publique(MDP_LUNDI, "lundi")))
    (depot / "ressources.json").write_text(json.dumps({"rubriques": [{"nom": "Docs", "documents": [{"fichier": "a.pdf", "titre": "Règlement"}]}],
                                                       "espaces": [{"chemin": "mardi", "fichier": "espace-mardi.html", "titre": "Version complète"}]}),
                                           encoding="utf-8")
    e = journal.etat_du_club(site, publier.cle(MDP_SITE), depot, MDP_LUNDI)
    assert e["joueurs"]["111"] == {"nom": "Paul MARTIN", "virtuels": 914.75, "classement_virtuel": 9, "classement": 9, "mensuels": 900,
                                   "parties": {"1": ["2026-11-20", "Championnat", "DURAND Léa", 850, True, 5]}}
    v1 = e["equipes"]["france:v1"]
    assert (v1["rang"], v1["nb"], v1["rencontres"]["5"]["score"], v1["rencontres"]["5"]["feuille"]) == (2, 2, [23, 19], "complet")
    assert e["equipes"]["france:v1f"]["rencontres"]["5"]["feuille"] is None  # « VAIRES 1 » n'est pas l'équipe féminine
    assert e["indivs"] == {"Critérium|Tour 2|2026-11-15": {"titre": "Tour 2", "competition": "Critérium", "date": "2026-11-15",
                                                           "horaire": None, "lieu": None, "joueurs": {"111": "Paul MARTIN"},
                                                           "resultats": {"111": [2, 3, 1]}}}
    assert e["site"]["documents"] == {"Docs|a.pdf": {"rubrique": "Docs", "titre": "Règlement"}}
    assert e["site"]["marathonien"] == {"soirees": 2, "derniere": "2026-12-07", "matchs": 3}
    assert e["site"]["affiche"] == "2026-12-03T07:00" and e["effectif"]["111"]["categorie"] == "V40"


def test_branche_dans_la_mise_a_jour_et_les_copies():
    racine = Path(__file__).resolve().parent.parent
    workflow = (racine / ".github/workflows/mise-a-jour.yml").read_text(encoding="utf-8")
    etape = workflow.split("- name: Journal des mises à jour (/log/)")[1].split("- name:")[0]
    assert "MOT_DE_PASSE_LUNDI: ${{ secrets.MOT_DE_PASSE_LUNDI }}" in etape and "continue-on-error: true" in etape
    assert 'python -m ttvaires.journal site --en-ligne "${{ steps.pages.outputs.base_url }}"' in etape
    assert workflow.index("Journal des mises à jour (/log/)") < workflow.index("- name: Espace club sur le site GitHub")
    assert "fetch-depth: 100" in workflow and 'echo "DEBUT_MAJ=$(date +%s)" >> "$GITHUB_ENV"' in workflow
    netlify = (racine / "ttvaires/netlify.py").read_text(encoding="utf-8")
    assert "shutil.copytree(site / journal.CHEMIN, dossier / journal.CHEMIN, dirs_exist_ok=True)" in netlify
    # aucun lien vers /log/ dans les pages du site
    for gabarit in (racine / "ttvaires").glob("gabarit*.html"):
        if gabarit.name != "gabarit_journal.html":
            assert "/log/" not in gabarit.read_text(encoding="utf-8"), gabarit.name


def test_copie_rechiffree_de_gg_laisse_le_journal(tmp_path):
    """03/12/2026 : la copie /gg/ rechiffre les pages du site avec une autre clé ; /log/ (clé de /mardi/) n'en fait pas
    partie (sinon : InvalidTag, copie Netlify et Cloudflare ratée) ; il est copié tel quel dans la copie."""
    from ttvaires import netlify

    site = tmp_path / "site"
    site.mkdir()
    _page(site, "effectif.html", {"joueurs": []})
    h = journal.ajouter(None, journal.entree(None, etat_fictif(), maintenant=datetime(2026, 12, 3, 7, 5)), etat_fictif())
    journal.publier_journal(site, h, MDP_LUNDI)
    netlify.copie_rechiffree(site, tmp_path / "gg", publier.cle(MDP_SITE), publier.cle("autre-de-test"))
    assert (tmp_path / "gg" / "effectif.html").exists() and not (tmp_path / "gg" / "log").exists()
