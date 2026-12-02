"""Roi du lundi (01/12/2026) : données de la page /mardi/, contrôles d'une mise à jour. Données fictives."""

import json
import re
from pathlib import Path

import pytest

from ttvaires import roi_du_lundi as roi


def donnees():
    return {
        "names": {"AA": "Joueur A", "BB": "Joueur B", "CC": "Joueur C", "DD": "Joueur D"},
        "officialDate": "2026-11-09",
        "official": [{"id": "AA", "base": 20}, {"id": "BB", "base": 15}, {"id": "CC", "base": 9}],
        "officialIncrementDates": ["2026-11-16"],
        "sheets": [
            {"date": "2026-11-09", "ids": ["AA", "BB", "CC"], "win": 2, "loss": 1, "presence": 2},
            {"date": "2026-11-16", "ids": ["AA", "BB", "CANCEL", "DD"], "win": 4, "loss": 2, "presence": 2,
             "zeroPresence": ["DD"]},
        ],
        "matches": [
            {"date": "2026-11-09", "winner": "AA", "loser": "BB"},
            {"date": "2026-11-09", "winner": "CC", "loser": "AA"},
            {"date": "2026-11-16", "winner": "BB", "loser": "AA"},
            {"date": "2026-11-16", "winner": "DD", "loser": "BB"},
        ],
        "scoreAdjustments": [{"date": "2026-11-16", "id": "CC", "points": 3, "note": "fictif"}],
    }


def test_points_soiree_ordinaire_et_bonus():
    p = roi.points_par_date(donnees())
    # 09/11 : 2 par victoire, 1 par défaite, 2 de présence
    assert p["2026-11-09"] == {"AA": 2 + 1 + 2, "BB": 1 + 2, "CC": 2 + 2}
    # 16/11 bonus : 4/2, présence toujours 2 ; CANCEL et zeroPresence sans présence ; ajustement sans match
    assert p["2026-11-16"] == {"AA": 2 + 2, "BB": 4 + 2 + 2, "DD": 4, "CC": 3}


def test_officiel_estime_base_du_pdf_plus_soirees_suivantes():
    off = roi.officiel_estime(donnees())
    assert off == {"AA": 20 + 4, "BB": 15 + 8, "CC": 9 + 3, "DD": 4}  # 09/11 déjà dans le PDF : pas recompté
    d = donnees()
    d["officialIncrementDates"] = ["2026-11-09", "2026-11-16"]
    with pytest.raises(ValueError):
        roi.officiel_estime(d)


def test_anomalies():
    assert roi.anomalies(donnees()) == []
    d = donnees()
    d["matches"] += [{"date": "2026-11-09", "winner": "BB", "loser": "AA"},  # même paire, même soir
                     {"date": "2026-11-09", "winner": "DD", "loser": "AA"},  # DD absent le 09/11
                     {"date": "2026-11-16", "winner": "AA", "loser": "AA"}]
    d["sheets"][0]["ids"].append("ZZ")
    d["scoreAdjustments"].append({"date": "2026-11-23", "id": "AA", "points": 1})
    a = roi.anomalies(d)
    assert "2026-11-09 : rencontre en double (AA-BB)" in a
    assert "2026-11-09 : rencontre d'un joueur absent de la feuille (DD-AA)" in a
    assert "2026-11-16 : joueur contre lui-même (AA)" in a
    assert "2026-11-09 : identifiant inconnu ZZ" in a
    assert "ajustement d'une soirée sans feuille : 2026-11-23" in a


def test_extraire_injecter_aller_retour(tmp_path):
    page = ('<!doctype html><script id="sourceData" type="application/json">{"a":1}</script>'
            "<script>let x = 1;</script>")
    d = donnees()
    d["names"]["AA"] = "Nom </script> piégé"
    nouvelle = roi.injecter(page, d)
    assert nouvelle.endswith("<script>let x = 1;</script>") and nouvelle.count("</script>") == 2
    assert roi.extraire(nouvelle) == d
    assert roi.extraire(roi.injecter(nouvelle, d)) == d  # deux fois : rien n'est doublé
    with pytest.raises(ValueError):
        roi.extraire("<p>pas de données</p>")
    # En ligne de commande
    (tmp_path / "p.html").write_text(page, encoding="utf-8")
    (tmp_path / "d.json").write_text(json.dumps(donnees()), encoding="utf-8")
    roi.main(["injecter", str(tmp_path / "p.html"), str(tmp_path / "d.json"), str(tmp_path / "n.html")])
    roi.main(["extraire", str(tmp_path / "n.html"), str(tmp_path / "e.json")])
    assert json.loads((tmp_path / "e.json").read_text(encoding="utf-8")) == donnees()


def test_bilan(capsys):
    lignes = roi.bilan(donnees(), "BB")
    assert lignes[0] == "2026-11-09 : 2 rencontres, 3 présents, 12 points (barème 2/1, présence 2)"
    assert "total : 4 rencontres, 31 points, 4 joueurs ayant joué, 2 soirées" in lignes
    assert "BB : 3 matchs, 1 victoires, 2 défaites, 11 points" in lignes
    assert lignes[-1] == "officiel estimé (tête) : AA 24, BB 23, CC 12, DD 4"


def test_onglet_images_ajoute_une_seule_fois():
    """Onglet « Images » (01/12/2026) : bouton, panneau, style et script ajoutés à la page ; refaire ne double rien."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button></nav>'
            '<main><section id="ranking" class="panel"></section><section id="players" class="panel"><div id="playerMetrics" class="metrics generated"></div></section></main>'
            '<script id="sourceData" type="application/json">{}</script><script>let x;</script></body></html>')
    une = roi.avec_images(page)
    assert roi.avec_images(une) == une
    assert une.count('<button data-tab="images">') == 1 and une.count('<section id="images"') == 1
    assert une.index('<button data-tab="images">') < une.index('data-tab="ranking"')
    assert une.index('<script id="roiImages">') > une.index("<script>let x;</script>")  # après l'application
    assert 'id="roiImagesListe" class="generated"' in une  # vidé par l'export HTML de la page
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    for f in ("imageClassement", "imageOfficiel", "imageComparaison", "officialStats", "sportStats", "confrontationColor"):
        assert f in js
    for titre in ('"Rang"', '"Joueur"', '"Points"', '"Moy"', '"Matchs"', '"V"', '"D"', '"%V"', '"Total"', '"Lundis"'):
        assert titre in js
    with pytest.raises(ValueError):
        roi.avec_images("<html><body></body></html>")


def test_corrections_de_l_application():
    """Moyenne par présence dans le classement officiel estimé (01/12/2026) : ajoutée une seule fois ; page
    différente de celle prévue : erreur plutôt qu'une correction au mauvais endroit."""
    (avant, apres), = [c for c in roi.CORRECTIONS if "Prés. cumulées" in c[0]]
    page = "<script>" + "\n".join(a for a, _ in roi.CORRECTIONS) + "</script>"  # toutes les corrections attendues
    une = roi.corriger(page)
    assert une.count('label:"Moy. / présence"') == 1 and roi.corriger(une) == une
    assert "p.points/p.presence" in une
    with pytest.raises(ValueError):
        roi.corriger("<script>autre page</script>")
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert '{ titre: "Moy", largeur: 130, valeur: (p) => p.presence ? nombre(p.points / p.presence, 1, 1) : "—" }' in js


def test_telechargements_relayes_dans_l_application_android():
    """Application Android (01/12/2026) : la page à mot de passe s'affiche par document.write, qui efface le relais
    des téléchargements de l'application (« Téléchargement impossible depuis cette page ») ; la page le refait,
    sur window et avant celui de l'application (un seul enregistrement), pour les images et les exports."""
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert 'if (window.Appli && typeof window.Appli.enregistrer === "function" && !window.__roiRelais)' in js
    assert 'window.addEventListener("click", (ev) => {' in js and "ev.stopImmediatePropagation();" in js
    assert 'closest("a[download]")' in js and "/^(blob|data):/.test(lien.href)" in js
    assert 'window.Appli.enregistrer(nom, type || "application/octet-stream", base64)' in js
    appli = (Path(__file__).resolve().parent.parent / "android/assets/appli.js").read_text(encoding="utf-8")
    assert 'Appli[methode](nom || "fichier", blob.type || "application/octet-stream", await base64(blob))' in appli


def test_moyennes_soiree_bonus_ramenee_au_bareme_normal():
    """Onglet Classement (01/12/2026) : moyenne de points par présence avec chaque soirée bonus ramenée au barème
    normal (4/2 → 2/1, présence toujours 2, ajustement divisé de même) et moyenne de matchs par présence."""
    moy = roi.moyennes(donnees())
    # AA : 09/11 victoire + défaite + présence = 5 ; 16/11 bonus, une défaite : 1 + 2 (et non 2 + 2) → 8 / 2
    assert moy["AA"] == (4.0, 1.5)
    assert moy["BB"] == (4.0, 1.5)  # 3 le 09/11 ; 16/11 victoire et défaite ramenées à 2 + 1, présence 2
    assert moy["CC"] == (5.5, 1.0)  # 4 le 09/11, ajustement de 3 un soir bonus compté 1,5
    assert "DD" not in moy  # jamais compté présent (zeroPresence)
    # Toutes les corrections de l'application : une fois chacune, dans l'ordre
    page = "<script>" + "\n".join(avant for avant, _ in roi.CORRECTIONS) + "</script>"
    une = roi.corriger(page)
    assert all(une.count(apres) == 1 for _, apres in roi.CORRECTIONS) and roi.corriger(une) == une
    assert "normalPoints+=w*2+l*1+p*s.presence+(s.win>0?adj*2/s.win:adj);" in une
    assert 'label:"Matchs / présence"' in une and 'label:"Moy. / présence (bonus ramené)"' in une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert '{ titre: "Moy", largeur: 90, valeur: (p) => nombre(p.normalAverage, 1, 1) },' in js
    assert '{ titre: "Moy M", largeur: 100, valeur: (p) => nombre(p.matchAverage, 1, 1) },' in js



def test_onglet_statistiques_participants_et_matchs():
    """Onglet « Statistiques » (01/12/2026) : participants et matchs de chaque lundi, en courbes (une mesure par
    courbe, axe à partir de 0) et en tableau ; ajouté une seule fois avec l'onglet Images."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button></nav>'
            '<main><section id="ranking" class="panel"></section><section id="players" class="panel"><div id="playerMetrics" class="metrics generated"></div></section></main><script>let x;</script></body></html>')
    une = roi.avec_images(page)
    assert roi.avec_images(une) == une
    assert une.count('<button data-tab="stats">') == 1 and une.count('<section id="stats"') == 1
    for ident in ("roiStatsChiffres", "roiStatsParticipants", "roiStatsMatchs", "roiStatsTableau"):
        assert f'id="{ident}"' in une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert 'return f.ids.filter((i) => i && i !== "CANCEL" && !exclus.has(i));' in js  # comme presents()
    assert "matchs = DATA.matches.filter((m) => m.date === s.date).length;" in js
    assert 'graphique($("roiStatsParticipants"), { dates, bonus, unite: "participants",' in js
    assert 'graphique($("roiStatsMatchs"), { dates, bonus, unite: "matchs",' in js
    # mêmes comptes que le contrôle Python : présents et rencontres de chaque soirée
    d = donnees()
    assert [len(roi.presents(f)) for f in d["sheets"]] == [3, 2]


def test_points_virtuels_pour_les_exploits():
    """Exploits (01/12/2026) : relevé des points virtuels du club rapproché par le nom (accents, majuscules et ordre
    des mots sans importance) ; homonymes et inconnus laissés sans points ; un relevé par jour, remplacé le même jour."""
    d = donnees()
    virtuel = {"joueurs": [
        {"prenom": "Joueur", "nom": "A", "virtuels": 630.25}, {"prenom": "JOUEUR", "nom": "b", "virtuels": 880},
        {"prenom": "Joueur", "nom": "C", "virtuels": 700}, {"prenom": "joueur", "nom": "C", "virtuels": 701},  # homonymes
        {"prenom": "Autre", "nom": "Z", "virtuels": None}]}
    d["names"]["BB"] = "B Joueur"
    releve, manquants = roi.points_virtuels(d, virtuel, "2026-12-01")
    assert releve == {"date": "2026-12-01", "source": "classement virtuel du club", "points": {"AA": 630.25, "BB": 880.0}}
    assert manquants == ["CC", "DD"]
    roi.ajouter_points_virtuels(d, releve)
    roi.ajouter_points_virtuels(d, dict(releve, points={"AA": 640}))  # même jour : remplacé
    roi.ajouter_points_virtuels(d, dict(releve, date="2026-11-15"))
    assert [(r["date"], r["points"].get("AA")) for r in d["virtualPoints"]] == [("2026-11-15", 630.25), ("2026-12-01", 640)]


def test_huit_statistiques_dans_l_onglet():
    """Les 8 statistiques (01/12/2026) : course au titre, évolution du rang, intensité, assiduité, séries, exploits
    d'après le classement virtuel, bilan contre le top 5, image de l'onglet."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button></nav>'
            '<main><section id="ranking" class="panel"></section><section id="players" class="panel"><div id="playerMetrics" class="metrics generated"></div></section></main><script>let x;</script></body></html>')
    une = roi.avec_images(page)
    for ident in ("roiStatsIntensite", "roiStatsCourse", "roiStatsRangs", "roiStatsExploits", "roiStatsTop5",
                  "roiStatsAssiduite", "roiStatsSeries", "roiS-course", "roiS-exploits"):
        assert f'id="{ident}"' in une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert "const SEUIL_EXPLOIT = 100;" in js
    assert "intensite: participants ? 2 * matchs / participants : 0" in js
    assert 'const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"];' in js
    assert "for (const x of releves) if (x.date <= jour) r = x;" in js  # relevé du jour ou d'avant
    assert '["statistiques", "Statistiques", imageStatistiques],' in js
    for f in ("function course()", "function evolutionRangs()", "function sectionExploits()", "function bilanTop5()",
              "function assiduite()", "function seriesSoirees()", "function officielDansLeTemps()"):
        assert f in js


def test_courbes_avec_toutes_les_valeurs_tant_qu_il_y_a_peu_de_lundis():
    """Courbes des lundis (01/12/2026) : la valeur de chaque lundi tant qu'il y en a 12 au plus (au-dessus du point s'il
    est plus haut que ses voisins, sinon en dessous), toutes les dates ; plus de liste « sans points virtuels »."""
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert "const toutesLesValeurs = (n, large) => n <= 12 && (n < 2 || large / (n - 1) >= 34);" in js
    assert "if (!plusieurs && toutesLesValeurs(n, large)) {" in js and "if (toutesLesValeurs(n, (droite - gauche) / 2)) {" in js
    assert "Math.floor(large / 40)" in js
    assert "sans points virtuels" not in js


def test_neuf_statistiques_de_plus():
    """9 statistiques de plus (01/12/2026) : effet bonus, écart au leader, surperformance (courbe calée sur les matchs
    du lundi), nuage assiduité ou niveau, face à face (rivalités, bêtes noires et clients, jamais rencontrés), forme du
    moment, records (une soirée par joueur)."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button></nav>'
            '<main><section id="ranking" class="panel"></section><section id="players" class="panel"><div id="playerMetrics" class="metrics generated"></div></section></main><script>let x;</script></body></html>')
    une = roi.avec_images(page)
    for ident in ("roiStatsBonus", "roiStatsEcart", "roiStatsNiveau", "roiStatsNuage", "roiStatsFaceAFace", "roiStatsForme",
                  "roiStatsRecords", "roiS-niveau", "roiS-face", "roiS-forme", "roiS-records"):
        assert f'id="{ident}"' in une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    for f in ("function effetBonus()", "function ecartLeader()", "function faceAFace()", "function probabilite()", "function niveau()",
              "function nuage()", "function forme()", "function records()"):
        assert f in js
    assert "const ll = ecarts.reduce((t, e) => t - Math.log(1 + Math.pow(10, -e / s)), 0);" in js  # vraisemblance, échelle calée
    assert "Math.ceil((tete - p) / 2)" in js  # victoires pour rattraper (2 points la victoire)
    assert "!vus.has(x.id) && vus.add(x.id)" in js  # records : 3 joueurs différents
    assert "r.v === 0 && r.d >= 2" in js and "r.d === 0 && r.v >= 2" in js  # bête noire, client
    assert "presences[id] >= 2" in js  # habitués
    assert "l.mr - l.ms >= 2" in js  # forme : ▲ à partir de 2 points



def _page_application():
    """Page factice qui a tout ce que la version légère retire ou corrige (même textes que la vraie application)."""
    onglets = ["ranking", "days", "roster", "players", "h2h", "mobile"] + roi.ONGLETS_RETIRES
    nav = "".join(f'<button data-tab="{o}">{o}</button>' for o in onglets)
    sections = "".join(f'<section id="{o}" class="panel" hidden><p>Notes {o}</p><input id="champ_{o}">'
                       + ('<div id="playerMetrics" class="metrics generated"></div>' if o == "players" else "") + '</section>' for o in onglets)
    fonctions = "".join(f"function {f}(a){{if(a){{return '{{}}';}}const x=\"}}\";return x;}}\n" for f in roi.FONCTIONS_VIDEES)
    code = ("\n".join(a for a, _ in roi.CORRECTIONS) + "\n" + "\n".join(a for a, _ in roi.CORRECTIONS_LEGERES) + "\n"
            + fonctions + 'const opponentNotes={"RR":[20,"À éviter"],"SG":[25,"Durée normale"]};\n'
            + "const t=x?'Provisoire : A / B exclu en attente. ':'';")
    donnees = donnees_completes()
    return ('<html><head><title>Roi</title><style>a{}</style></head><body><header><h1>Le Roi du lundi</h1><p>Suivi personnel</p>'
            f'</header><nav>{nav}</nav><main><div class="banner">Note de mise à jour</div><h2>Classement personnel depuis le 02/11</h2>{sections}'
            '<footer>Version au 30 novembre</footer></main><script id="sourceData" type="application/json">'
            + json.dumps(donnees) + "</script><script>" + code + "</script></body></html>")


def donnees_completes():
    d = donnees()
    d.update(decisions=[["2026-11-16", 1, 2, "note"]], routePrefs={"excluded": ["BB"]}, projectionPrefs={"BB": 1}, audit30=["x"],
             pending23="pending", officialHistory={"2026-11-02": []}, mobileComparison={"players": ["AA"]})
    d["names"]["ZZ"] = "Joueur jamais venu"
    d["sheets"][0].update(photo="data:image/jpeg;base64,AAAA", source="Lecture de la photo, note")
    d["scoreAdjustments"][0]["note"] = "décision privée"
    d["virtualPoints"] = [{"date": "2026-12-01", "source": "x", "points": {"AA": 600, "ZZ": 700}}]
    return d


def test_version_legere_pour_lundi_sans_mot_de_passe():
    """/lundi/ (01/12/2026) : même page que /mardi/ sans les onglets officiel estimé, projections, parcours, mémo,
    feuilles, contrôles et sauvegarde ; personne mis en avant ; aucune note privée ni dans les données ni dans le code ;
    invisible pour les moteurs de recherche ; témoin du club pour l'application."""
    leger = roi.version_legere(_page_application())
    assert re.findall(r'<button data-tab="(\w+)">', leger) == ["images", "stats", "calendrier", "ranking", "interactif", "days", "roster",
                                                                "players", "h2h", "mobile"]
    for o in roi.ONGLETS_RETIRES:  # panneau gardé vide (le code de l'application attend ses repères)
        assert f'<section id="{o}" class="panel" hidden><div id="champ_{o}"></div></section>' in leger
        assert f"Notes {o}" not in leger
    for f in roi.FONCTIONS_VIDEES:
        assert f"function {f}(){{}}" in leger
    for prive in ("Durée normale", "À éviter", "Provisoire", "Note de mise à jour", "Suivi personnel", "data:image/jpeg",
                  "Lecture de la photo", "décision privée", "Joueur jamais venu", 'excluded:["RR"]', "points de GG"):
        assert prive not in leger, prive
    d = roi.extraire(leger)
    assert d["official"] == [] and d["decisions"] == [] and d["officialIncrementDates"] == []
    assert not {"routePrefs", "projectionPrefs", "audit30", "pending23", "officialHistory", "mobileComparison"} & set(d)
    assert "ZZ" not in d["names"] and d["virtualPoints"][0]["points"] == {"AA": 600}
    assert d["scoreAdjustments"] == [{"date": "2026-11-16", "id": "CC", "points": 3}]
    assert '<meta name="robots" content="noindex, nofollow">' in leger and 'content="cvtt-vaires-cle-club"' in leger
    assert "<h2>Classement depuis le 02/11</h2>" in leger
    assert "<p>Résultats depuis le 09/11/2026 · mise à jour : 16/11/2026</p>" in leger
    assert "window.ROI_LEGER=true;" in leger and '<div id="roiStatsCourse"' not in leger and '<div id="roiStatsNuage"' not in leger
    assert '<div id="roiStatsTop5"' in leger and '<div id="roiStatsExploits"' in leger
    assert 'const storeKey="roi-lundi-leger-' in leger
    assert 'showTab("h2h");' in leger and 'showTab("mobile");' not in leger  # arrivée sur Confrontations
    # La version complète (/mardi/) garde tout
    complet = roi.preparer(_page_application())
    assert "window.ROI_LEGER=true;" not in complet and '<div id="roiStatsCourse"' in complet
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert '.filter(([nom]) => !(LEGER && nom === "officiel-estime"));' in js  # pas d'image de l'officiel estimé
    assert 'const cls = (id) => (!LEGER && id === "GG" ? "gg" : "");' in js


def test_nouveau_nom_marathonien_du_lundi():
    """01/12/2026 : « Roi du lundi » devient « Le Marathonien du lundi » (gagne le plus assidu, qui joue le plus de
    matchs) : titre, en-tête et fichiers exportés de la page, bandeau et fichiers des images, textes des statistiques."""
    page = ('<html><head><title>Roi du lundi — 30 novembre 2026</title></head><body><header><h1>Le Roi du lundi</h1></header>'
            '<script>download(x,"Roi_du_Lundi_30_Novembre_Mobile.html");download(y,"Roi_du_Lundi_Sauvegarde_30_Novembre.json");'
            + "\n".join(a for a, _ in roi.CORRECTIONS) + "</script></body></html>")
    une = roi.corriger(page)
    assert "<title>Le Marathonien du lundi — 30 novembre 2026</title>" in une and "<h1>Le Marathonien du lundi</h1>" in une
    assert '"Marathonien_du_Lundi_30_Novembre_Mobile.html"' in une and "Roi" not in une and roi.corriger(une) == une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert 'const NOM = "Le Marathonien du lundi";' in js and 'ecrire(g, "🏃 " + NOM' in js
    assert 'fichier = "Marathonien_du_lundi_" + nom' in js
    assert not re.search(r"\b[Rr]oi du lundi\b|👑|au roi", js)
    assert "roi du lundi" not in roi.panneau_stats().lower() and "roi du lundi" not in roi.panneau_stats(True).lower()


def test_badges_marathonien_du_mois_sociable_et_calendrier():
    """01/12/2026 : badges (Fidèle, Marathon, Globe-trotter, Invaincu, Tombeur ; aussi dans la fiche joueur), le
    Marathonien du mois, le plus sociable, onglet Calendrier (périodes, soirées bonus, lundis sans séance)."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button></nav>'
            '<main><section id="ranking" class="panel"></section><section id="players" class="panel">'
            '<div id="playerMetrics" class="metrics generated"></div></section></main><script>let x;</script></body></html>')
    for leger in (False, True):
        une = roi.avec_images(page, leger=leger)
        assert roi.avec_images(une, leger=leger) == une
        assert une.count('<button data-tab="calendrier">') == 1 and une.count('<section id="calendrier"') == 1
        assert une.count('<div id="playerMetrics" class="metrics generated"></div><div id="roiBadgesJoueur" class="generated"></div>') == 1
        for ident in ("roiStatsBadges", "roiStatsMois", "roiStatsSociable", "roiCalendrier"):
            assert f'id="{ident}"' in une
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    for regle in ('"au moins 10 matchs en une soirée"', '"au moins 15 adversaires différents"', "x.v >= 3 && x.d === 0",
                  "a.size >= 15", "x.v + x.d >= 10", "const SEUIL_TOMBEUR = 200;"):
        assert regle in js
    assert '["Période 1", "2026-09-21", "2026-12-18"]' in js and '"2027-05-24"' in js and '"2026-10-19": "vacances de la Toussaint"' in js
    assert "new MutationObserver(badgesFiche).observe(fiche, { childList: true });" in js



def test_classement_par_periode_sur_mardi_seulement():
    """01/12/2026 : l'onglet Classement reste le classement unique de tous les lundis ; /mardi/ a en plus un onglet
    « Par période » (juste après Classement), /lundi/ non."""
    page = ('<html><head><style>a{}</style></head><body><header><h1>T</h1></header><nav><button data-tab="ranking">Classement</button><button data-tab="days">S</button>'
            '</nav><main><section id="ranking" class="panel"></section><section id="players" class="panel">'
            '<div id="playerMetrics" class="metrics generated"></div></section></main><script>let x;</script></body></html>')
    complet, leger = roi.avec_images(page), roi.avec_images(page, leger=True)
    assert re.findall(r'<button data-tab="(\w+)">', complet) == ["images", "stats", "calendrier", "ranking", "periodes", "interactif", "days"]
    assert roi.avec_images(complet) == complet and complet.count('<section id="periodes"') == 1
    assert '<button data-tab="periodes">' not in leger and 'id="roiPeriodes"' not in leger
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    assert "const dansPeriode = (p) => feuilles.filter((f) => f.date >= p[1] && f.date <= p[2]);" in js


def test_logo_a_gauche_du_titre_sur_lundi_et_mardi():
    """02/12/2026 : le logo du Marathonien (public, intégré à la page) à gauche du titre, sur /mardi/ et sur /lundi/ ;
    refaire la page ne le double pas."""
    from PIL import Image
    assert Image.open(roi.LOGO).size == (256, 256) and roi.LOGO.stat().st_size < 20_000
    complet, leger = roi.preparer(_page_application()), roi.version_legere(_page_application())
    for page in (complet, leger):
        assert page.count('<img class="roi-logo" src="data:image/png;base64,') == 1
        assert re.search(r'<header><img class="roi-logo" [^>]*alt="Logo du Marathonien du lundi"><h1>Le Marathonien du lundi</h1>', page)
        assert ".roi-logo{grid-row:1/3;" in page
    assert roi.avec_images(complet) == complet
    assert "<p>Résultats depuis le 09/11/2026 · mise à jour : 16/11/2026</p>" in roi.version_legere(complet)  # page déjà faite


def test_classement_interactif_lundis_comptes_comme_des_matchs_officiels():
    """02/12/2026 : chaque match du lundi compté comme un match de championnat (barème FFTT, coefficient 1, écart des
    points virtuels des deux joueurs CE lundi-là) ; interactif = virtuels du jour + total des lundis ; sans points
    virtuels : 500. Valeurs calculées à la main avec le barème."""
    d = donnees()
    d["virtualPoints"] = [{"date": "2026-11-09", "points": {"AA": 900, "BB": 880, "CC": 600}},
                          {"date": "2026-11-16", "points": {"AA": 905, "BB": 870, "CC": 610}},
                          {"date": "2026-11-17", "points": {"AA": 910, "BB": 860, "CC": 615}}]
    # 09/11 : AA (900) bat BB (880), écart 20 : +6 / −5 ; CC (600) bat AA (900), écart 300 : +22 / −16 (anormal)
    # 16/11 : BB (870) bat AA (905), écart 35 : +7 / −6 (anormal) ; DD (sans virtuels : 500) bat BB (870), écart 370 : +22 / −16
    c = roi.classement_interactif(d)
    assert c == {"AA": {"virtuel": 910, "lundis": -16, "interactif": 894, "matchs": 3},
                 "BB": {"virtuel": 860, "lundis": -14, "interactif": 846, "matchs": 3},
                 "CC": {"virtuel": 615, "lundis": 22, "interactif": 637, "matchs": 1},
                 "DD": {"virtuel": 500, "lundis": 22, "interactif": 522, "matchs": 1}}
    d["matches"][3]["excludeH2H"] = True  # retiré des confrontations : ne compte pas non plus ici
    assert roi.classement_interactif(d)["DD"] == {"virtuel": 500, "lundis": 0, "interactif": 500, "matchs": 0}


def test_virtuels_au_soir_de_chaque_lundi_et_points_de_competition():
    """Les virtuels d'un lundi = ceux d'aujourd'hui moins les points des parties jouées après ; les points gagnés en
    compétition depuis le premier lundi (total, nombre de parties)."""
    virtuel = {"joueurs": [{"prenom": "Joueur", "nom": "A", "virtuels": 950, "parties": [
        {"date": "2026-11-01", "points": 5}, {"date": "2026-11-12", "points": 3}, {"date": "2026-11-20", "points": -2}]},
        {"prenom": "Joueur", "nom": "B", "virtuels": None}]}
    releves, competition = roi.releves_des_lundis(donnees(), virtuel)
    assert [(r["date"], r["points"]) for r in releves] == [("2026-11-09", {"AA": 949}), ("2026-11-16", {"AA": 952})]
    assert competition == {"depuis": "2026-11-09", "points": {"AA": [1, 2]}}
    d = donnees()
    d["competitionGains"] = {"depuis": "2026-11-09", "points": {"AA": [1, 2], "ZZ": [4, 1]}}
    assert roi.donnees_legeres(d)["competitionGains"]["points"] == {"AA": [1, 2]}  # /lundi/ : joueurs venus seulement


def test_onglet_et_image_du_classement_interactif():
    """L'onglet sur /lundi/ et /mardi/ (après Classement, et Par période sur /mardi/), l'image téléphone, et le même
    barème que le calcul des points virtuels du site (resultats.BAREME)."""
    from ttvaires.resultats import BAREME
    js = roi.IMAGES_JS.read_text(encoding="utf-8")
    bareme = json.loads(re.search(r"const BAREME_FFTT = (\[.*?\]\]);", js, re.S).group(1))
    assert [tuple(None if x is None else x for x in ligne) for ligne in bareme] == BAREME
    assert f"const SANS_VIRTUEL = {roi.POINTS_SANS_VIRTUEL};" in js
    assert '["classement-interactif", "Classement interactif", imageInteractif],' in js
    # image : Lundis en vert ou rouge (points des lundis), Virtuel selon les points gagnés en compétition depuis le 1er lundi
    assert "couleur: (p) => couleurGain(p.gains) }" in js and "couleur: (p) => gainCompet(p) === null ? null : couleurGain(gainCompet(p)) }" in js
    assert "(col.couleur && col.couleur(p)) || C.texte" in js
    # 02/12 : une ligne par joueur (rang et places gagnées côte à côte) et colonnes triables d'un clic sur le titre
    assert "<td>' + x.rank + \" \" + flecheCourte(x.rangVirtuel - x.rank)" in js and 'data-tri="' in js
    assert re.search(r"const TRI_INTERACTIF = \{ rang: .*?interactif: .*?lundis: .*?virtuel: .*?matchs: ", js, re.S)
    for long, court in (("Rang", "Pos"), ("Interactif", "Int."), ("Lundis", "Lun."), ("Virtuel", "Virt."), ("Matchs", "NB")):  # téléphone
        assert f'"{long}", "{court}"]' in js
    assert ".roi-court{display:none}@media(max-width:650px){.roi-long{display:none}.roi-court{display:inline}}" in roi.STYLE_IMAGES
    # noms sur téléphone : prénom et initiale du nom (plus de lettres si deux joueurs se ressemblent)
    assert "function nomsCourts(ids)" in js and 'esc(nomDe(x.id)) + \'</span><span class="roi-court">\' + esc(courts[x.id])' in js
    for page in (roi.preparer(_page_application()), roi.version_legere(_page_application())):
        assert page.count('<button data-tab="interactif">') == 1 and page.count('<div id="roiInteractif" class="generated">') == 1
