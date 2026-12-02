"""Roi du lundi : outil de mise à jour de la page de l'espace /mardi/ (et /lundi/).

Le « Marathonien du lundi » (appelé « Roi du lundi » jusqu'au 01/12/2026 : gagne le plus assidu, qui vient le plus
de lundis et joue le plus de matchs, pas forcément le meilleur) est une compétition interne du club, le lundi soir : chaque joueur présent rencontre qui il veut,
les résultats sont notés sur une feuille (grille joueurs × joueurs, photographiée), et un classement est publié par le
club en PDF de temps en temps. La page (une application HTML autonome, créée d'abord avec ChatGPT, 13 onglets) garde
toutes ses données dans <script id="sourceData" type="application/json"> ; elle calcule tout le reste elle-même.

Ce module ne contient AUCUNE donnée réelle (le dépôt est public) : il sait seulement extraire les données d'une page,
les remettre dans la page, et refaire les calculs pour contrôler une mise à jour (mêmes règles que la page) :
- soirée ordinaire : victoire 2 points, défaite 1, présence 2 ; soirée bonus : 4, 2 et présence toujours 2 ;
- une rencontre retenue (matches) compte une fois, même si les deux cases de la feuille la notent ;
- présence : chaque joueur inscrit sur la feuille (sauf « CANCEL » et zeroPresence) ;
- ajustements de points (scoreAdjustments) : des points, jamais un match ;
- classement officiel estimé : la base du dernier PDF + uniquement les soirées de officialIncrementDates.

La page est publiée scellée (voir ressources.py : mot de passe à part) ; la version de travail n'est jamais dans le
dépôt. Usage :

    python -m ttvaires.roi_du_lundi extraire page.html donnees.json
    python -m ttvaires.roi_du_lundi injecter page.html donnees.json nouvelle_page.html
    python -m ttvaires.roi_du_lundi verifier donnees.json            (bilan en chiffres et initiales seulement)
    python -m ttvaires.roi_du_lundi virtuels donnees.json virtuel.json --date AAAA-MM-JJ   (points virtuels : exploits)
    python -m ttvaires.roi_du_lundi images page.html nouvelle_page.html  (corrections de l'application, onglet Images)
    python -m ttvaires.roi_du_lundi leger page.html page_lundi.html       (version légère pour /lundi/, sans mot de passe)
"""

import argparse
import base64
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

DONNEES = re.compile(r'(<script id="sourceData" type="application/json">)(.*?)(</script>)', re.S)
ANNULE = "CANCEL"

# Onglet « Images » (01/12/2026) : trois images pour le téléphone (classement, officiel estimé, comparaison
# du top 5), dessinées dans la page par roi_du_lundi_images.js avec les calculs de l'application
IMAGES_JS = Path(__file__).with_name("roi_du_lundi_images.js")
# Logo du Marathonien (02/12/2026, fourni par le club ; public, pas besoin de le chiffrer) : à gauche du titre, sur
# /lundi/ et /mardi/. Intégré à la page (data:), pour que la page de travail s'ouvre seule aussi. Recadré, carré de
# 256 px en 16 couleurs (10 Ko) à partir de l'image fournie.
LOGO = Path(__file__).with_name("logo_marathonien.png")
BOUTON_IMAGES = ('<button data-tab="images">📱 Images</button><button data-tab="stats">📊 Statistiques</button>'
                 '<button data-tab="calendrier">📅 Calendrier</button>')
# Onglet « Calendrier » (01/12/2026) : lundis de la saison, soirées bonus, fin des périodes (roi_du_lundi_images.js)
PANNEAU_CALENDRIER = ('<section id="calendrier" class="panel" hidden><div class="card"><h2>Calendrier des lundis</h2>'
                      '<div id="roiCalendrier" class="generated"></div></div></section>')
# Onglet « Par période » (01/12/2026, /mardi/ seulement : /lundi/ garde le seul classement unique), après Classement
BOUTON_PERIODES = '<button data-tab="periodes">🗓️ Par période</button>'
PANNEAU_PERIODES = ('<section id="periodes" class="panel" hidden><div class="card"><h2>Classement par période</h2>'
                    '<div id="roiPeriodes" class="generated"></div></div></section>')
# Onglet « Classement interactif » (02/12/2026, /lundi/ et /mardi/) : après Classement (et Par période sur /mardi/)
BOUTON_INTERACTIF = '<button data-tab="interactif">📈 Classement interactif</button>'
PANNEAU_INTERACTIF = ('<section id="interactif" class="panel" hidden><div class="card"><h2>Classement interactif</h2>'
                      '<div id="roiInteractif" class="generated"></div></div></section>')
# Fiche joueur : ses badges, sous ses chiffres
BADGES_FICHE = '<div id="roiBadgesJoueur" class="generated"></div>'
PANNEAU_IMAGES_SEUL = (
    '<section id="images" class="panel" hidden><div class="card"><h2>Images pour le téléphone</h2>'
    '<p class="muted">Faites avec les données de cette page, à télécharger.</p>'
    '<div class="toolbar"><button id="roiImagesTout" type="button" class="primary">Tout télécharger</button></div>'
    '<div id="roiImagesListe" class="generated"></div></div></section>')
# Onglet « Statistiques » (01/12/2026), contenu fait par roi_du_lundi_images.js : (bouton du haut, bloc, version complète
# seulement). La version légère (/lundi/ sans mot de passe) n'a rien qui montre le classement officiel estimé.
BLOCS_STATS = [
    (("roiS-lundis", "Lundis"), '<div id="roiStatsChiffres" class="metrics generated"></div>'
     '<h3 id="roiS-lundis">Participants chaque lundi</h3><p class="muted">Joueurs comptés présents sur la feuille (lignes barrées '
     'ou annulées non comptées).</p><div id="roiStatsParticipants" class="roi-courbe generated"></div>'
     '<h3>Matchs chaque lundi</h3><p class="muted">Rencontres retenues de la soirée.</p>'
     '<div id="roiStatsMatchs" class="roi-courbe generated"></div>'
     '<h3>Intensité : matchs joués par participant</h3><p class="muted">Un match compte pour ses deux joueurs : '
     '2 × matchs ÷ participants.</p><div id="roiStatsIntensite" class="roi-courbe generated"></div>'
     '<h3>Tous les lundis</h3><div id="roiStatsTableau" class="generated"></div><div id="roiStatsBonus" class="generated"></div>', False),
    (("roiS-course", "🏁 Course"), '<h3 id="roiS-course">🏁 Course au titre</h3><p class="muted">Points au classement officiel du top 5 '
     'de l’officiel estimé (et GG) : PDF publiés, puis estimation (points creux).</p>'
     '<div id="roiStatsCourse" class="roi-courbe generated"></div><div id="roiStatsEcart" class="generated"></div>', True),
    (("roiS-rangs", "📈 Rangs"), '<h3 id="roiS-rangs">📈 Évolution du rang</h3><p class="muted">Rang au classement officiel à chaque date '
     '(ex æquo à égalité de points, « est. » : estimation) ; évolution sur les 4 dernières semaines.</p>'
     '<div id="roiStatsRangs" class="generated"></div>', True),
    (("roiS-exploits", "⭐ Exploits"), '<h3 id="roiS-exploits">⭐ Exploits (classement virtuel)</h3>'
     '<div id="roiStatsExploits" class="generated"></div>', False),
    (("roiS-niveau", "📊 Niveau"), '<h3 id="roiS-niveau">📊 Niveau et lundi</h3><h4>Surperformance</h4>'
     '<div id="roiStatsNiveau" class="generated"></div>', False),
    (None, '<h4>Assiduité ou niveau</h4><p class="muted">Chaque joueur selon ses points virtuels et ses points au classement : en '
     'haut à gauche, les assidus qui grimpent grâce à leur présence ; en bas à droite, les forts joueurs qui viennent peu. Touche '
     'un point pour le détail.</p><div id="roiStatsNuage" class="roi-courbe generated"></div>', True),
    (("roiS-top5", "🎯 Top 5"), '<h3 id="roiS-top5">🎯 Bilan contre le top 5</h3><div id="roiStatsTop5" class="generated"></div>', False),
    (("roiS-face", "⚔️ Face à face"), '<h3 id="roiS-face">⚔️ Face à face</h3><div id="roiStatsFaceAFace" class="generated"></div>', False),
    (("roiS-forme", "🌡️ Forme"), '<h3 id="roiS-forme">🌡️ Forme du moment</h3><div id="roiStatsForme" class="generated"></div>', False),
    (("roiS-badges", "🏅 Badges"), '<h3 id="roiS-badges">🏅 Badges</h3><div id="roiStatsBadges" class="generated"></div>', False),
    (("roiS-mois", "🏆 Du mois"), '<h3 id="roiS-mois">🏆 Le Marathonien du mois</h3><div id="roiStatsMois" class="generated"></div>', False),
    (("roiS-sociable", "🤝 Sociable"), '<h3 id="roiS-sociable">🤝 Le plus sociable</h3><div id="roiStatsSociable" class="generated"></div>', False),
    (("roiS-records", "🏆 Records"), '<h3 id="roiS-records">🏆 Records sur une soirée</h3>'
     '<div id="roiStatsRecords" class="generated"></div>', False),
    (("roiS-assiduite", "📅 Assiduité"), '<h3 id="roiS-assiduite">📅 Assiduité</h3><div id="roiStatsAssiduite" class="generated"></div>', False),
    (("roiS-series", "🔥 Séries"), '<h3 id="roiS-series">🔥 Séries</h3><p class="muted">L’ordre des matchs dans la soirée n’est pas sur '
     'la feuille : les séries se comptent en soirées (une absence ne coupe pas la série). Soirée gagnante : plus de victoires que '
     'de défaites.</p><div id="roiStatsSeries" class="generated"></div>', False),
]


def panneau_stats(leger=False):
    blocs = [(b, h) for b, h, complet in BLOCS_STATS if not (leger and complet)]
    return ('<section id="stats" class="panel" hidden><div class="card"><h2>Statistiques des lundis</h2>'
            '<p class="muted">Touche une courbe pour lire la valeur d’un lundi. L’image de cet onglet est dans 📱 Images.</p>'
            '<div class="roi-aller">' + "".join(f'<button type="button" data-aller="{c}">{t}</button>' for (c, t), _ in
                                                (x for x in blocs if x[0])) + '</div>'
            + "".join(h for _, h in blocs) + '</div></section>')


PANNEAU_IMAGES = PANNEAU_IMAGES_SEUL + panneau_stats()
STYLE_IMAGES = (
    '<style id="roiImagesStyle">.roi-image{margin:0 0 22px;max-width:560px}.roi-image img{display:block;width:100%;'
    'height:auto;border:1px solid #dbe3ec;border-radius:8px}.roi-image figcaption{display:flex;align-items:center;'
    'justify-content:space-between;gap:10px;margin:0 0 8px}.roi-telecharger{border:1px solid #b8c9d9;border-radius:8px;'
    'background:white;color:#183c5b;padding:7px 12px;text-decoration:none}.roi-telecharger:hover{background:#e8f2fb}'
    '.roi-courbe{position:relative;max-width:760px;margin:4px 0 8px;touch-action:pan-y}.roi-courbe svg{max-width:100%}'
    '.roi-bulle{position:absolute;pointer-events:none;background:#fff;border:1px solid #dbe3ec;border-radius:8px;'
    'padding:6px 10px;box-shadow:0 2px 8px rgba(0,0,0,.12);font-size:13px;color:#52657a;white-space:nowrap}'
    '.roi-bulle b{display:block;font-size:16px;color:#1e293b}.roi-bulle .roi-ligne b{display:inline;font-size:14px}'
    '.roi-bulle i,.roi-cle i{display:inline-block;width:14px;height:3px;border-radius:2px;vertical-align:middle;margin-right:6px}'
    '.roi-legende{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:#1e293b;margin:4px 0 6px}'
    '.roi-aller{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}.roi-aller button{padding:5px 10px;font-size:13px}'
    '.roi-tableau{white-space:normal}.roi-tableau td,.roi-tableau th{padding:8px 8px}.roi-tableau td:first-child,.roi-tableau th:first-child{white-space:normal;'
    'min-width:7em}.roi-monte{color:#0a7d2c;font-weight:700}.roi-baisse{color:#b42318;font-weight:700}'
    '.roi-points{letter-spacing:2px;color:#257de0;white-space:nowrap}.roi-podium{display:grid;gap:10px;margin:12px 0}'
    '.roi-exploit{display:grid;grid-template-columns:auto 1fr;column-gap:12px;align-items:center;border-radius:12px;padding:12px 14px;'
    'background:#f1f4f7}.roi-exploit-1{background:#fff6d8}.roi-exploit-3{background:#fbeee3}.roi-medaille{grid-row:span 3;font-size:30px}'
    '.roi-exploit strong{font-size:20px;color:#17446a}.roi-exploit small{color:#52657a}h4{margin:16px 0 4px}'
    '.roi-pastille{display:inline-block;width:12px;height:12px;border-radius:50%;margin:0 2px;vertical-align:middle}'
    '.roi-records{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin:8px 0}'
    '.roi-record{background:#f0f5fa;border-radius:10px;padding:10px 14px}.roi-record h4{margin:2px 0 6px}'
    '.roi-record ol{margin:0;padding-left:22px}.roi-record li{margin:3px 0}'
    '.roi-badge{display:inline-block;background:#f0f5fa;border:1px solid #d5dfea;border-radius:16px;padding:4px 10px;margin:2px 4px 2px 0}'
    '.roi-jours{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:6px;margin:8px 0 14px}'
    '.roi-jour{border:1px solid #d5dfea;border-radius:10px;padding:7px 8px;background:#fff}.roi-jour b{display:block;font-size:15px}'
    '.roi-jour small{display:block;color:#52657a;font-size:12px;line-height:1.3}.roi-jour.joue{background:#e9f6ee;border-color:#b9e0c8}'
    '.roi-jour.exclu{background:#f3f4f6;color:#8a94a3;border-style:dashed}.roi-jour.avant{background:#f8fafc;color:#8a94a3}'
    '.roi-jour.bonus{box-shadow:inset 0 0 0 2px #f2c94c}.roi-jour.prochain{border:2px solid #194b73;background:#eaf3fc}'
    # classement interactif : une ligne par joueur (rang et places gagnées côte à côte), titres cliquables pour trier ;
    # sur téléphone, le tableau défile de côté avec le rang et le nom qui restent à gauche
    '#roiInterTableau .scroll{overflow-x:auto}#roiInterTableau .roi-tableau td,#roiInterTableau .roi-tableau th{white-space:nowrap}'
    '#roiInterTableau .roi-tableau td:first-child,#roiInterTableau .roi-tableau th:first-child{min-width:0}'
    '#roiInterTableau th button{cursor:pointer;font:inherit;font-weight:650;white-space:nowrap}'
    '#roiInterTableau th[aria-sort] button{color:#0b5cad}'
    # titres courts sur téléphone (Pos, Int., Virt., NB), expliqués sous le tableau
    '.roi-court{display:none}@media(max-width:650px){.roi-long{display:none}.roi-court{display:inline}}'
    '@media(max-width:650px){#roiInterTableau .roi-tableau{font-size:13px}#roiInterTableau .roi-tableau td,'
    '#roiInterTableau .roi-tableau th{padding:7px 5px}#roiInterTableau td:nth-child(-n+2),#roiInterTableau th:nth-child(-n+2)'
    '{position:sticky;z-index:1;background:#fff}#roiInterTableau tbody tr:nth-child(even) td:nth-child(-n+2){background:#f8fafc}'
    '#roiInterTableau tr.gg td:nth-child(-n+2){background:#e2f1ff}#roiInterTableau th:nth-child(-n+2){background:#eaf0f6}'
    '#roiInterTableau td:first-child,#roiInterTableau th:first-child{left:0;width:4.4em;min-width:4.4em;max-width:4.4em;'
    'box-sizing:border-box}#roiInterTableau td:nth-child(2),#roiInterTableau th:nth-child(2){left:4.4em;'
    'box-shadow:inset -1px 0 0 #dce5ee}}'
    # logo à gauche du titre et de la ligne des dates (pastille blanche : le logo est bleu foncé, comme l'en-tête)
    'header{display:grid;grid-template-columns:auto 1fr;column-gap:20px;align-items:center}header h1{align-self:end}'
    'header p{align-self:start}.roi-logo{grid-row:1/3;width:108px;height:108px;border-radius:18px;background:#fff;'
    'box-shadow:0 2px 10px rgba(0,0,0,.25)}@media(max-width:650px){header{column-gap:12px}header h1{font-size:22px}'
    '.roi-logo{width:58px;height:58px;border-radius:10px}}</style>')
# Corrections de l'application elle-même (code de la page, sans données), appliquées par preparer() : (avant, après).
# Déjà faites : rien ne change ; texte d'origine introuvable : erreur (la page a changé, à revoir).
CORRECTIONS = [
    # 01/12/2026 : moyenne de points par présence dans le classement officiel estimé (total ÷ présences cumulées)
    ('{key:"basePresence",label:"Prés. PDF"},{key:"presence",label:"Prés. cumulées"}],rows);',
     '{key:"basePresence",label:"Prés. PDF"},{key:"presence",label:"Prés. cumulées"},{key:"average",'
     'label:"Moy. / présence",value:p=>p.presence?p.points/p.presence:null,'
     'render:p=>p.presence?fmt(p.points/p.presence):"—"}],rows);'),
    # 01/12/2026 : onglet Classement, moyenne de points par présence avec chaque soirée bonus ramenée au barème
    # normal (victoire 2, défaite 1, présence 2 ; un ajustement de soirée bonus divisé de même), et moyenne de
    # matchs par présence. Les autres onglets (et l'officiel estimé : total ÷ présences) ne changent pas.
    ('let wins=0,losses=0,points=0,presence=0,matchPoints=0;',
     'let wins=0,losses=0,points=0,presence=0,matchPoints=0,normalPoints=0;'),
    ('days[s.date]=mp+p*s.presence+adj;wins+=w;losses+=l;matchPoints+=mp;points+=days[s.date];presence+=p;',
     'days[s.date]=mp+p*s.presence+adj;wins+=w;losses+=l;matchPoints+=mp;points+=days[s.date];presence+=p;'
     'normalPoints+=w*2+l*1+p*s.presence+(s.win>0?adj*2/s.win:adj);'),
    ('average:presence?points/presence:null,',
     'average:presence?points/presence:null,normalAverage:presence?normalPoints/presence:null,'
     'matchAverage:presence?(wins+losses)/presence:null,'),
    ('const cols=[{key:"rank",label:"Rang"},...baseCols()];',
     'const cols=[{key:"rank",label:"Rang"},...baseCols().flatMap(c=>c.key==="average"?[{key:"normalAverage",'
     'label:"Moy. / présence (bonus ramené)",render:p=>p.normalAverage===null?"—":fmt(p.normalAverage)}]'
     ':c.key==="matches"?[c,{key:"matchAverage",label:"Matchs / présence",'
     'render:p=>p.matchAverage===null?"—":fmt(p.matchAverage)}]:[c])];'),
    ('Moyenne / présence : points divisés par les présences comptées.',
     'Moyenne / présence : points divisés par les présences comptées, chaque soirée bonus ramenée au barème normal '
     '(victoire 2, défaite 1, présence 2). Matchs / présence : matchs joués divisés par les présences comptées.'),
]
BAREME_NORMAL = {"win": 2, "loss": 1}  # soirée ordinaire (une soirée bonus : 4 et 2 ; présence toujours 2)
_ANCIENS = [re.compile(r'<button data-tab="interactif">.*?</button>', re.S), re.compile(r'<section id="interactif" class="panel".*?</section>', re.S),
            re.compile(r'<button data-tab="periodes">.*?</button>', re.S), re.compile(r'<section id="periodes" class="panel".*?</section>', re.S),
            re.compile(r'<button data-tab="calendrier">.*?</button>', re.S), re.compile(r'<section id="calendrier" class="panel".*?</section>', re.S),
            re.compile(r'<div id="roiBadgesJoueur" class="generated"></div>'),
            re.compile(r'<button data-tab="stats">.*?</button>', re.S), re.compile(r'<section id="stats" class="panel".*?</section>', re.S),
            re.compile(r'<button data-tab="images">.*?</button>', re.S), re.compile(r'<section id="images" class="panel".*?</section>', re.S),
            re.compile(r'<style id="roiImagesStyle">.*?</style>', re.S), re.compile(r'<script id="roiImages">.*?</script>', re.S),
            re.compile(r'<img class="roi-logo"[^>]*>')]


def extraire(html):
    m = DONNEES.search(html)
    if not m:
        raise ValueError('bloc <script id="sourceData"> introuvable')
    return json.loads(m.group(2))


def injecter(html, donnees):
    """La page avec ces données (le reste de la page inchangé)."""
    texte = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    if not DONNEES.search(html):
        raise ValueError('bloc <script id="sourceData"> introuvable')
    return DONNEES.sub(lambda m: m.group(1) + texte + m.group(3), html, count=1)


# 01/12/2026 : le nom de la compétition dans la page (titre, en-tête, fichiers exportés) ; les dates du titre et des
# fichiers changent chaque semaine, d'où des motifs plutôt que des textes exacts
NOM = "Le Marathonien du lundi"
RENOMMAGES = [(re.compile(r"<title>(?:Le )?[Rr]oi du [Ll]undi"), "<title>" + NOM), (re.compile(r"<h1>Le [Rr]oi du [Ll]undi</h1>"),
              f"<h1>{NOM}</h1>"), (re.compile(r'"Roi_du_Lundi_'), '"Marathonien_du_Lundi_')]


def corriger(html):
    """La page avec les corrections de l'application (CORRECTIONS), chacune une seule fois, et le nouveau nom."""
    for motif, nouveau in RENOMMAGES:
        html = motif.sub(nouveau, html)
    for avant, apres in CORRECTIONS:
        if apres in html:
            continue
        if html.count(avant) != 1:
            raise ValueError(f"correction impossible, texte introuvable : {avant[:60]}")
        html = html.replace(avant, apres, 1)
    return html


def preparer(html):
    """La page prête à publier : corrections de l'application et onglet « Images » (refaire ne change rien)."""
    return avec_images(corriger(html))


def avec_images(html, leger=False):
    """La page avec les onglets « Images » et « Statistiques » (ajoutés, ou remplacés s'ils y sont déjà : deux fois de
    suite, même page). `leger` : version de /lundi/ sans mot de passe (rien sur le classement officiel estimé)."""
    js = IMAGES_JS.read_text(encoding="utf-8")
    if "</script" in js.lower():
        raise ValueError("roi_du_lundi_images.js ne doit pas contenir </script>")
    for motif in _ANCIENS:
        html = motif.sub("", html, count=1)
    panneaux = (PANNEAU_IMAGES_SEUL + panneau_stats(leger) + PANNEAU_CALENDRIER + ("" if leger else PANNEAU_PERIODES)
                + PANNEAU_INTERACTIF)
    for repere, avant in [('<button data-tab="ranking">', BOUTON_IMAGES), ('<section id="ranking"', panneaux),
                          ("</head>", STYLE_IMAGES)]:
        if html.count(repere) != 1:
            raise ValueError(f"repère introuvable dans la page : {repere}")
        html = html.replace(repere, avant + repere, 1)
    if not leger:  # bouton juste après celui du Classement
        html, n = re.subn(r'(<button data-tab="ranking">.*?</button>)', lambda m: m.group(1) + BOUTON_PERIODES, html, count=1, flags=re.S)
        if not n:
            raise ValueError("repère introuvable dans la page : bouton Classement")
    html, n = re.subn(r'(<button data-tab="ranking">.*?</button>(?:<button data-tab="periodes">.*?</button>)?)',
                      lambda m: m.group(1) + BOUTON_INTERACTIF, html, count=1, flags=re.S)
    if not n:
        raise ValueError("repère introuvable dans la page : bouton Classement")
    if html.count("<header>") != 1:
        raise ValueError("repère introuvable dans la page : <header>")
    logo = "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode()
    html = html.replace("<header>", f'<header><img class="roi-logo" src="{logo}" alt="Logo du Marathonien du lundi">', 1)
    fiche = '<div id="playerMetrics" class="metrics generated"></div>'
    if html.count(fiche) != 1:
        raise ValueError("repère introuvable dans la page : fiche joueur")
    html = html.replace(fiche, fiche + BADGES_FICHE, 1)
    fin = html.rindex("</body>")
    drapeau = "window.ROI_LEGER=true;" if leger else ""
    return html[:fin] + '<script id="roiImages">' + drapeau + js + "</script>" + html[fin:]


# ---------------------------------------------------------------- /lundi/ : version légère, sans mot de passe
# (01/12/2026) La même page que /mardi/ sans les onglets ci-dessous, sans personne mis en avant (pas de surlignage de
# GG), sans rien du classement officiel estimé ; les notes personnelles (mémo, parcours, notes sur les adversaires,
# décisions, photos des feuilles) sont retirées des données ET du code de la page (elle est publique).
ONGLETS_RETIRES = ["official", "projection", "route", "memo", "sheets", "audit", "backup"]
# Fonctions de l'application vidées : elles ne servent qu'aux onglets retirés (et contiennent des notes)
FONCTIONS_VIDEES = ["renderOfficial", "renderSheet", "sheetTotals", "renderAudit", "projectionModel", "renderProjection",
                    "routeModel", "chooseRoute", "renderRoute", "applyDecision23", "renderStatus23", "exportHTML"]
CORRECTIONS_LEGERES = [
    # Personne mis en avant : ni étiquette « GG » à côté du nom, ni ligne surlignée, ni chiffres de GG en tête
    ('(p.id==="GG"?\' <span class="tag">GG</span>\':"")', '""'),
    ("'<tr class=\"'+(p.id===\"GG\"?\"gg\":\"\")+'\">'", "'<tr>'"),
    ('metric(gg.points,"points de GG")+metric(rank(gg,all),"rang de GG")',
     'metric(Math.max(0,...all.map(p=>p.points)),"points du 1er")+metric(all.length,"joueurs classés")'),
    # Choix de départ (fiche joueur, confrontations, comparaison mobile) : les premiers du classement, pas GG
    ('$(id).value=DATA.names[old]?old:id==="h2hB"?"SG":"GG";',
     '$(id).value=DATA.names[old]?old:(stats().sort((a,b)=>b.points-a.points)[id==="h2hB"?1:0]||{}).id;'),
    ("players:['GG','SG','FR','FP','JL']", "players:stats().sort((a,b)=>b.points-a.points).slice(0,5).map(p=>p.id)"),
    # Notes personnelles écrites dans le code
    ('excluded:["RR"]', "excluded:[]"),
    ('[...(p.excluded||[]),"RR"]', "[...(p.excluded||[])]"),
    # Copie gardée par le navigateur : à part de celle de /mardi/
    ('const storeKey="roi-lundi-complet-', 'const storeKey="roi-lundi-leger-'),
    # Onglet ouvert à l'arrivée (01/12/2026) : Confrontations (/mardi/ garde la comparaison mobile)
    ('validData(DATA);populate();renderAll();showTab("mobile");', 'validData(DATA);populate();renderAll();showTab("h2h");'),
]
NOTES_DANS_LE_CODE = [re.compile(r"const opponentNotes=\{.*?\};", re.S), re.compile(r"'Provisoire : [^']*'")]
DONNEES_PRIVEES = ["routePrefs", "projectionPrefs", "audit30", "pending23", "officialHistory", "mobileComparison"]


def donnees_legeres(donnees):
    """Les données de la version légère : résultats seulement (pas de notes, décisions, photos ni classement officiel)."""
    d = json.loads(json.dumps(donnees))
    for cle in DONNEES_PRIVEES:
        d.pop(cle, None)
    d["decisions"], d["official"], d["officialIncrementDates"] = [], [], []
    for f in d["sheets"]:
        f.pop("photo", None)
        f.pop("source", None)
    d["scoreAdjustments"] = [{k: a[k] for k in ("date", "id", "points")} for a in d.get("scoreAdjustments") or []]
    utiles = {i for f in d["sheets"] for i in f["ids"]} | {m[c] for m in d["matches"] for c in ("winner", "loser")}
    d["names"] = {i: n for i, n in d["names"].items() if i in utiles}
    for r in d.get("virtualPoints") or []:
        r["points"] = {i: v for i, v in r["points"].items() if i in utiles}
    if d.get("competitionGains"):
        d["competitionGains"]["points"] = {i: v for i, v in d["competitionGains"]["points"].items() if i in utiles}
    return d


def _fin_de_bloc(code, debut):
    """Indice juste après l'accolade qui ferme le bloc ouvert en code[debut] (chaînes et commentaires sautés)."""
    i, prof = debut, 0
    while i < len(code):
        c = code[i]
        if c in "\"'`":
            i += 1
            while code[i] != c:
                i += 2 if code[i] == "\\" else 1
        elif code.startswith("//", i):
            i = code.index("\n", i)
        elif code.startswith("/*", i):
            i = code.index("*/", i) + 1
        elif c == "{":
            prof += 1
        elif c == "}":
            prof -= 1
            if prof == 0:
                return i + 1
        i += 1
    raise ValueError("bloc non fermé")


def _vider_fonction(html, nom):
    m = re.search(r"function " + nom + r"\([^)]*\)\s*\{", html)
    if not m:
        raise ValueError(f"fonction {nom} introuvable")
    return html[:m.start()] + f"function {nom}(){{}}" + html[_fin_de_bloc(html, m.end() - 1):]


def _alleger(html, donnees):
    for onglet in ONGLETS_RETIRES:  # bouton retiré ; panneau remplacé par ses seuls repères vides (le code les attend)
        html, n = re.subn(r'<button data-tab="%s">.*?</button>' % onglet, "", html, count=1, flags=re.S)
        m = re.search(r'<section id="%s" class="panel".*?</section>' % onglet, html, re.S)
        if not n or not m:
            raise ValueError(f"onglet {onglet} introuvable")
        reperes = "".join(f'<div id="{i}"></div>' for i in re.findall(r'\bid="([^"]+)"', m.group(0)) if i != onglet)
        html = html[:m.start()] + f'<section id="{onglet}" class="panel" hidden>{reperes}</section>' + html[m.end():]
    for nom in FONCTIONS_VIDEES:
        html = _vider_fonction(html, nom)
    for avant, apres in CORRECTIONS_LEGERES:
        if html.count(avant) != 1:
            raise ValueError(f"version légère : texte introuvable : {avant[:60]}")
        html = html.replace(avant, apres, 1)
    for motif in NOTES_DANS_LE_CODE:
        html = motif.sub(lambda m: "const opponentNotes={};" if m.group(0).startswith("const") else "''", html)
    html = re.sub(r'<div class="banner">.*?</div>', "", html, count=1, flags=re.S)  # notes de mise à jour
    html = html.replace("<h2>Classement personnel depuis", "<h2>Classement depuis", 1)  # le suivi n'est plus « le mien »
    jours = sorted(f["date"] for f in donnees["sheets"])
    fr = lambda d: "/".join(reversed(d.split("-")))
    html = re.sub(r"(<header>(?:<img[^>]*>)?<h1>[^<]*</h1>)<p>.*?</p>", lambda m: m.group(1) + f"<p>Résultats depuis le {fr(jours[0])} · "
                  f"mise à jour : {fr(jours[-1])}</p>", html, count=1, flags=re.S)
    html = re.sub(r"<footer>.*?</footer>", '<footer><span id="matchFooter"></span> rencontres retenues.</footer>', html,
                  count=1, flags=re.S)
    # Page publique sans lien : pas dans les moteurs de recherche ; témoin du club pour l'application Android
    html = html.replace("<head>", '<head><meta name="robots" content="noindex, nofollow">'
                        '<meta name="cvtt-cle" content="cvtt-vaires-cle-club">', 1)
    return html


def version_legere(html):
    """/lundi/ (01/12/2026) : à partir de la page de travail (données et application), la version sans mot de passe pour
    les joueurs du roi du lundi. Voir ONGLETS_RETIRES, FONCTIONS_VIDEES, CORRECTIONS_LEGERES, donnees_legeres."""
    d = donnees_legeres(extraire(html))
    html = corriger(injecter(html, d))
    return avec_images(_alleger(html, d), leger=True)


def presents(feuille):
    """Joueurs qui touchent la prime de présence ce soir-là."""
    exclus = set(feuille.get("zeroPresence") or [])
    return [i for i in feuille["ids"] if i and i != ANNULE and i not in exclus]


def points_par_date(donnees):
    """{date: {id: points}} : victoires, défaites, présence et ajustements de chaque soirée."""
    res = {}
    matchs = defaultdict(list)
    for m in donnees["matches"]:
        matchs[m["date"]].append(m)
    ajust = defaultdict(list)
    for a in donnees.get("scoreAdjustments") or []:
        ajust[a["date"]].append(a)
    for f in sorted(donnees["sheets"], key=lambda f: f["date"]):
        p = Counter()
        for m in matchs[f["date"]]:
            p[m["winner"]] += f["win"]
            p[m["loser"]] += f["loss"]
        for i in presents(f):
            p[i] += f["presence"]
        for a in ajust[f["date"]]:
            p[a["id"]] += a["points"]
        res[f["date"]] = dict(p)
    return res


def moyennes(donnees):
    """{id: (points par présence, soirées bonus ramenées au barème normal ; matchs par présence)} pour les joueurs
    présents au moins une fois : mêmes valeurs que l'onglet Classement (contrôle d'une mise à jour)."""
    matchs = defaultdict(list)
    for m in donnees["matches"]:
        matchs[m["date"]].append(m)
    ajust = defaultdict(list)
    for a in donnees.get("scoreAdjustments") or []:
        ajust[a["date"]].append(a)
    pts, nb, pres = Counter(), Counter(), Counter()
    for f in donnees["sheets"]:
        ici = set(presents(f))
        facteur = BAREME_NORMAL["win"] / f["win"] if f["win"] else 1
        for m in matchs[f["date"]]:
            pts[m["winner"]] += BAREME_NORMAL["win"]
            pts[m["loser"]] += BAREME_NORMAL["loss"]
            nb[m["winner"]] += 1
            nb[m["loser"]] += 1
        for i in ici:
            pts[i] += f["presence"]
            pres[i] += 1
        for a in ajust[f["date"]]:
            pts[a["id"]] += a["points"] * facteur
    return {i: (pts[i] / pres[i], nb[i] / pres[i]) for i in pres}


def _cle_nom(texte):
    """« Jérôme DURAND » et « DURAND Jerome » → même clé (sans accents, majuscules ni ordre des mots)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z]+", t)))


def points_virtuels(donnees, virtuel, jour):
    """Relevé des points virtuels (classement virtuel du club : données « virtuel » de ggping, joueurs avec nom,
    prénom et virtuels) pour les joueurs du roi du lundi, rapprochés par leur nom. Renvoie (relevé à mettre dans
    donnees["virtualPoints"], identifiants sans points : pas trouvés ou homonymes)."""
    index = defaultdict(list)
    for j in virtuel["joueurs"]:
        if isinstance(j.get("virtuels"), (int, float)):
            index[_cle_nom(f"{j.get('prenom', '')} {j.get('nom', '')}")].append(j["virtuels"])
    points, manquants = {}, []
    for i, nom in sorted(donnees["names"].items()):
        trouve = index.get(_cle_nom(nom), [])
        if len(trouve) == 1:
            points[i] = round(float(trouve[0]), 2)
        else:
            manquants.append(i)
    return {"date": jour, "source": "classement virtuel du club", "points": points}, manquants


def ajouter_points_virtuels(donnees, releve):
    """Ajoute le relevé (ou remplace celui du même jour) : les exploits d'un lundi prennent le dernier relevé fait
    ce jour-là ou avant (sinon le plus ancien)."""
    autres = [r for r in donnees.get("virtualPoints") or [] if r["date"] != releve["date"]]
    donnees["virtualPoints"] = sorted(autres + [releve], key=lambda r: r["date"])
    return donnees


# ---------------------------------------------------------------- Classement interactif (02/12/2026)
# Chaque match du lundi compté comme un vrai match de championnat de France : barème FFTT (resultats.BAREME),
# coefficient 1, écart entre les points virtuels des deux joueurs CE lundi-là (pas leur classement interactif).
# Classement interactif = points virtuels du jour + total gagné ou perdu les lundis depuis le premier lundi suivi
# (jamais remis à zéro). Sans points virtuels (non licencié, pas trouvé) : 500 points, comme un nouveau licencié.
# Calcul de référence ici ; la page fait le même (roi_du_lundi_images.js, onglet « Classement interactif »).
POINTS_SANS_VIRTUEL = 500


def releves_des_lundis(donnees, virtuel):
    """Points virtuels de chaque joueur à chaque lundi : ceux d'aujourd'hui moins les points des parties officielles
    jouées après ce lundi (virtuels = points de début de saison + points de toutes les parties de la saison, déjà
    multipliés par le coefficient). Et les points gagnés en compétition depuis le premier lundi : (relevés à mettre
    dans donnees["virtualPoints"], {"depuis", "points": {id: [points, parties]}})."""
    lundis = sorted({f["date"] for f in donnees["sheets"]})
    index = defaultdict(list)
    for j in virtuel["joueurs"]:
        if isinstance(j.get("virtuels"), (int, float)):
            index[_cle_nom(f"{j.get('prenom', '')} {j.get('nom', '')}")].append(j)
    releves, competition = {d: {} for d in lundis}, {}
    for i, nom in sorted(donnees["names"].items()):
        trouve = index.get(_cle_nom(nom), [])
        if len(trouve) != 1:
            continue
        j, parties = trouve[0], trouve[0].get("parties") or []
        for d in lundis:
            releves[d][i] = round(j["virtuels"] - sum(p["points"] for p in parties if p["date"] > d), 2)
        depuis = [p for p in parties if p["date"] >= lundis[0]]
        competition[i] = [round(sum(p["points"] for p in depuis), 2), len(depuis)]
    return ([{"date": d, "source": "classement virtuel du club, au soir du lundi", "points": releves[d]} for d in lundis],
            {"depuis": lundis[0], "points": competition})


def classement_interactif(donnees):
    """{id: {virtuel, lundis, interactif, matchs}} : voir plus haut. Les matchs retirés des confrontations
    (excludeH2H) ne comptent pas, comme pour les exploits."""
    from .resultats import points_partie

    releves = sorted(donnees.get("virtualPoints") or [], key=lambda r: r["date"])

    def virtuel(i, jour):  # dernier relevé fait ce jour-là ou avant (sinon le plus ancien)
        r = next((x for x in reversed(releves) if x["date"] <= jour), releves[0]) if releves else {"points": {}}
        v = r["points"].get(i)
        return v if isinstance(v, (int, float)) else POINTS_SANS_VIRTUEL

    joueurs = {i for f in donnees["sheets"] for i in f["ids"] if i and i != ANNULE}
    gains, matchs = Counter(), Counter()
    for m in donnees["matches"]:
        if m.get("excludeH2H"):
            continue
        g, p, d = m["winner"], m["loser"], m["date"]
        vg, vp = virtuel(g, d), virtuel(p, d)
        gains[g] += points_partie(vg, vp, True)
        gains[p] += points_partie(vp, vg, False)
        matchs[g] += 1
        matchs[p] += 1
        joueurs |= {g, p}
    fin = "9999-12-31"  # virtuels du jour : le dernier relevé
    return {i: {"virtuel": virtuel(i, fin), "lundis": round(gains[i], 2), "interactif": round(virtuel(i, fin) + gains[i], 2),
                "matchs": matchs[i]} for i in sorted(joueurs)}


def officiel_estime(donnees):
    """{id: points} : base du dernier classement officiel + soirées de officialIncrementDates."""
    par_date = points_par_date(donnees)
    total = Counter({o["id"]: o["base"] for o in donnees["official"]})
    for d in donnees.get("officialIncrementDates") or []:
        if d <= donnees["officialDate"]:
            raise ValueError(f"soirée {d} déjà comprise dans le classement officiel du {donnees['officialDate']}")
        total.update(par_date.get(d, {}))
    return dict(total)


def anomalies(donnees):
    """Contrôles : rencontres en double (même paire, même soir), joueur absent de la feuille, joueur contre lui-même,
    feuille en double, ajustement d'une soirée absente, identifiants inconnus."""
    res = []
    dates = Counter(f["date"] for f in donnees["sheets"])
    res += [f"soirée en double : {d}" for d, n in dates.items() if n > 1]
    inscrits = {f["date"]: set(f["ids"]) for f in donnees["sheets"]}
    vues = Counter()
    for m in donnees["matches"]:
        if m["winner"] == m["loser"]:
            res.append(f"{m['date']} : joueur contre lui-même ({m['winner']})")
        if m["date"] not in inscrits:
            res.append(f"{m['date']} : rencontre sans feuille")
        elif not {m["winner"], m["loser"]} <= inscrits[m["date"]]:
            res.append(f"{m['date']} : rencontre d'un joueur absent de la feuille ({m['winner']}-{m['loser']})")
        vues[(m["date"], frozenset((m["winner"], m["loser"])))] += 1
    res += [f"{d} : rencontre en double ({'-'.join(sorted(p))})" for (d, p), n in vues.items() if n > 1]
    connus = set(donnees["names"])
    for f in donnees["sheets"]:
        res += [f"{f['date']} : identifiant inconnu {i}" for i in f["ids"] if i and i != ANNULE and i not in connus]
    for a in donnees.get("scoreAdjustments") or []:
        if a["date"] not in inscrits:
            res.append(f"ajustement d'une soirée sans feuille : {a['date']}")
    return res


def bilan(donnees, joueur=None):
    """Résumé en chiffres (et initiales des identifiants) : par soirée et au total."""
    par_date = points_par_date(donnees)
    lignes = []
    nb = Counter(m["date"] for m in donnees["matches"])
    for f in sorted(donnees["sheets"], key=lambda f: f["date"]):
        lignes.append(f"{f['date']} : {nb[f['date']]} rencontres, {len(presents(f))} présents, {sum(par_date[f['date']].values())} points "
                      f"(barème {f['win']}/{f['loss']}, présence {f['presence']})")
    joueurs = {m[c] for m in donnees["matches"] for c in ("winner", "loser")}
    lignes.append(f"total : {len(donnees['matches'])} rencontres, {sum(sum(p.values()) for p in par_date.values())} points, "
                  f"{len(joueurs)} joueurs ayant joué, {len(donnees['sheets'])} soirées")
    if joueur:
        v = sum(1 for m in donnees["matches"] if m["winner"] == joueur)
        d = sum(1 for m in donnees["matches"] if m["loser"] == joueur)
        pts = sum(p.get(joueur, 0) for p in par_date.values())
        lignes.append(f"{joueur} : {v + d} matchs, {v} victoires, {d} défaites, {pts} points")
        if joueur in (moy := moyennes(donnees)):
            lignes.append(f"{joueur} : moyenne {moy[joueur][0]:.2f} points par présence (bonus ramené), "
                          f"{moy[joueur][1]:.2f} matchs par présence")
    off = officiel_estime(donnees)
    tete = sorted(off.items(), key=lambda x: (-x[1], x[0]))[:6]
    lignes.append("officiel estimé (tête) : " + ", ".join(f"{i} {p}" for i, p in tete))
    lignes += [f"! {a}" for a in anomalies(donnees)]
    return lignes


def main(arguments=None):
    p = argparse.ArgumentParser(prog="python -m ttvaires.roi_du_lundi", description="Marathonien du lundi (ex-roi du lundi) : données de la page")
    s = p.add_subparsers(dest="action", required=True)
    e = s.add_parser("extraire")
    e.add_argument("page", type=Path)
    e.add_argument("donnees", type=Path)
    i = s.add_parser("injecter")
    i.add_argument("page", type=Path)
    i.add_argument("donnees", type=Path)
    i.add_argument("sortie", type=Path)
    lg = s.add_parser("leger", help="version légère pour /lundi/ (sans mot de passe) à partir de la page de travail")
    lg.add_argument("page", type=Path)
    lg.add_argument("sortie", type=Path)
    g = s.add_parser("images", help="corrections de l'application et onglet Images (page prête à publier)")
    g.add_argument("page", type=Path)
    g.add_argument("sortie", type=Path)
    w = s.add_parser("virtuels", help="relevé des points virtuels du club (exploits de l'onglet Statistiques)")
    w.add_argument("donnees", type=Path)
    w.add_argument("virtuel", type=Path, help="données du classement virtuel (JSON de ggping : joueurs, nom, prénom, virtuels)")
    w.add_argument("--date", required=True, help="date du relevé, AAAA-MM-JJ")
    v = s.add_parser("verifier")
    v.add_argument("donnees", type=Path)
    v.add_argument("--joueur", help="identifiant d'un joueur pour son bilan (ex. GG)")
    a = p.parse_args(arguments)
    if a.action == "extraire":
        a.donnees.write_text(json.dumps(extraire(a.page.read_text(encoding="utf-8")), ensure_ascii=False, indent=1), encoding="utf-8")
    elif a.action == "leger":
        a.sortie.write_text(version_legere(a.page.read_text(encoding="utf-8")), encoding="utf-8")
    elif a.action == "images":
        a.sortie.write_text(preparer(a.page.read_text(encoding="utf-8")), encoding="utf-8")
    elif a.action == "virtuels":
        donnees = json.loads(a.donnees.read_text(encoding="utf-8"))
        virtuel = json.loads(a.virtuel.read_text(encoding="utf-8"))
        releve, manquants = points_virtuels(donnees, virtuel, a.date)
        # classement interactif (02/12/2026) : aussi les virtuels au soir de chaque lundi et les points de compétition
        lundis, donnees["competitionGains"] = releves_des_lundis(donnees, virtuel)
        for r in lundis + [releve]:
            donnees = ajouter_points_virtuels(donnees, r)
        a.donnees.write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(releve['points'])} joueurs avec des points virtuels ; sans (identifiants) : {', '.join(manquants) or 'aucun'}")
    elif a.action == "injecter":
        a.sortie.write_text(injecter(a.page.read_text(encoding="utf-8"), json.loads(a.donnees.read_text(encoding="utf-8"))),
                            encoding="utf-8")
    else:
        print("\n".join(bilan(json.loads(a.donnees.read_text(encoding="utf-8")), a.joueur)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
