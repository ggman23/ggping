"""Roi du lundi : outil de mise à jour de la page de l'espace /mardi/ (et /lundi/).

Le « Roi du lundi » est une compétition interne du club, le lundi soir : chaque joueur présent rencontre qui il veut,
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
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

DONNEES = re.compile(r'(<script id="sourceData" type="application/json">)(.*?)(</script>)', re.S)
ANNULE = "CANCEL"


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
    off = officiel_estime(donnees)
    tete = sorted(off.items(), key=lambda x: (-x[1], x[0]))[:6]
    lignes.append("officiel estimé (tête) : " + ", ".join(f"{i} {p}" for i, p in tete))
    lignes += [f"! {a}" for a in anomalies(donnees)]
    return lignes


def main(arguments=None):
    p = argparse.ArgumentParser(prog="python -m ttvaires.roi_du_lundi", description="Roi du lundi : données de la page")
    s = p.add_subparsers(dest="action", required=True)
    e = s.add_parser("extraire")
    e.add_argument("page", type=Path)
    e.add_argument("donnees", type=Path)
    i = s.add_parser("injecter")
    i.add_argument("page", type=Path)
    i.add_argument("donnees", type=Path)
    i.add_argument("sortie", type=Path)
    v = s.add_parser("verifier")
    v.add_argument("donnees", type=Path)
    v.add_argument("--joueur", help="identifiant d'un joueur pour son bilan (ex. GG)")
    a = p.parse_args(arguments)
    if a.action == "extraire":
        a.donnees.write_text(json.dumps(extraire(a.page.read_text(encoding="utf-8")), ensure_ascii=False, indent=1), encoding="utf-8")
    elif a.action == "injecter":
        a.sortie.write_text(injecter(a.page.read_text(encoding="utf-8"), json.loads(a.donnees.read_text(encoding="utf-8"))),
                            encoding="utf-8")
    else:
        print("\n".join(bilan(json.loads(a.donnees.read_text(encoding="utf-8")), a.joueur)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
