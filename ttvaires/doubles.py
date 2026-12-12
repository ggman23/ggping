"""Page « Doubles » (12/12/2026) : tous les doubles joués par les équipes de Vaires au championnat de France (hommes et
femmes) et au championnat des jeunes, pour connaître les meilleures paires, les meilleurs joueurs de double et le
bilan de chaque équipe.

Demande : « une page doubles qui reprend tous les doubles joués par les équipes de Vaires dans le championnat de France,
hommes, femmes et jeunes, afin de connaître les meilleures paires de doubles, les meilleurs joueurs de doubles, les
meilleurs par équipe etc. »

Aucune lecture de plus : ce sont les feuilles de match de la page « Feuilles de match » (resultats.recuperer_rencontres :
chaque partie y est marquée double ou simple, avec les deux joueurs de chaque côté, le score des manches et le
vainqueur). Le championnat de France est lu phase par phase : la page garde toute la saison (en phase 2, les feuilles
de la phase 1 sont relues, gardées en cache). Le championnat des jeunes couvre déjà toute la saison.

Statistiques (les mêmes dans la page, qui les refait selon les filtres choisis, et dans les images) :
- une paire = deux joueurs de Vaires, dans n'importe quel ordre ; classement : d'abord les paires qui ont joué au moins
  MIN_PAIRE doubles ensemble, au pourcentage de victoires, puis aux victoires, à la différence de manches et à celle des
  points des manches ;
- un joueur : tous ses doubles, quel que soit son partenaire (au moins MIN_JOUEUR doubles pour le classement) ;
  partenaires différents et meilleur partenaire (le plus de victoires ensemble) ;
- une équipe : bilan des doubles, double 1 et double 2 (ordre de la feuille : 9e et 10e parties chez les hommes ; les
  dames et les jeunes n'en jouent qu'un), paire la plus utilisée, meilleure paire, et ce que deviennent les rencontres
  selon les doubles (2 gagnés, 1 sur 2, aucun) ;
- perf : double gagné contre une paire qui a plus de points (somme des points des deux joueurs, ceux de la feuille) ;
  belle : double joué en 5 manches.
Un double gagné ou perdu par forfait (ou incomplet) est dans la liste mais pas dans les statistiques.

Points pour le club (12/12/2026) : « un classement de points gagnés par un joueur pour le club, en additionnant toutes
les victoires en simple et en double (par exemple 21 victoires en simple + 7 en double = 28 points) ; pour départager
les égalités, le pourcentage de victoires selon le nombre de matchs joués ». Un point par partie gagnée, simple ou double
(une victoire contre un adversaire absent compte : le point est pour le club) ; à égalité de points, le pourcentage de
victoires (victoires ÷ matchs joués) ; à égalité des deux, même rang.
"""

import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime

from . import fftt

MIN_PAIRE = 2
MIN_JOUEUR = 2
CHAMPIONNATS = {"france": "Championnat de France", "paris": "Championnat de Paris", "jeunes": "Championnat des jeunes"}
ORDRE_CH = {ch: i for i, ch in enumerate(CHAMPIONNATS)}


def texte_championnats(chs):
    """« championnat de France, de Paris et des jeunes » (ceux qui ont des parties)."""
    noms = [{"france": "de France", "paris": "de Paris", "jeunes": "des jeunes"}[c] for c in CHAMPIONNATS if c in chs]
    return "championnat " + (", ".join(noms[:-1]) + " et " + noms[-1] if len(noms) > 1 else (noms[0] if noms else "de France"))


def libelle(cle, division="", court=False):
    """« Vaires 2 », « Vaires 1 F », « Vaires 1 (−15) » (jeunes), « Vaires 1 (Paris) » ; court : « V2 », « V1 F », « V1 −15 »,
    « V1 Paris »."""
    ch, equipe = cle.split(":", 1)
    n = "".join(c for c in equipe if c.isdigit()) or "?"
    f = " F" if equipe.rstrip().endswith(" F") else ""
    age = ""
    if ch == "jeunes":
        m = re.search(r"(\d+)", division or "")
        age = f"−{m[1]}" if m else "jeunes"
    elif ch == "paris":
        age = "Paris"
    if court:
        return f"V{n}{f}" + (f" {age}" if age else "")
    return f"Vaires {n}{f}" + (f" ({age})" if age else "")


def _phase(jour):
    return fftt.phase_et_saison(date.fromisoformat(jour))[0]


def _retenir(joueurs, j, jour):
    connu = joueurs.get(j["licence"])
    if not connu or jour >= connu["date"]:
        joueurs[j["licence"]] = {"nom": j.get("nom") or "", "prenom": j.get("prenom") or "", "points": j.get("points"), "date": jour}


def extraire(donnees, championnat):
    """(doubles, joueurs, simples, divisions) des feuilles de match d'un championnat (resultats.recuperer_rencontres).
    Joueurs de Vaires : {licence: {nom, prenom, points}} (les points de leur feuille la plus récente). Simples : une
    ligne par partie de simple d'un joueur de Vaires au résultat connu (points pour le club). Divisions : {clé de
    l'équipe: division} (libellés)."""
    doubles, joueurs, simples, divisions = [], {}, [], {}
    for r in (donnees or {}).get("rencontres") or []:
        divisions[f"{championnat}:{r['equipe']}"] = r.get("division_courte") or r.get("division") or ""
        for i, p in enumerate(r.get("parties") or []):
            if p.get("double") or len(p.get("nous") or []) != 1 or not p["nous"][0].get("licence") or p.get("gagne") is None:
                continue
            _retenir(joueurs, p["nous"][0], r["date"])
            simples.append({"ch": championnat, "phase": _phase(r["date"]), "date": r["date"], "cle": f"{championnat}:{r['equipe']}",
                            "feminine": bool(r.get("feminine")), "i": i, "lic": p["nous"][0]["licence"], "gagne": bool(p["gagne"])})
        ds = [p for p in r.get("parties") or [] if p.get("double")]
        if not ds:
            continue
        bilan = [sum(p.get("gagne") is True for p in ds), sum(p.get("gagne") is False for p in ds)]
        for n, p in enumerate(ds, 1):
            nous = sorted((j for j in p.get("nous") or [] if j.get("licence")), key=lambda j: (-(j.get("points") or 0), j["licence"]))
            for j in nous:
                _retenir(joueurs, j, r["date"])
            doubles.append({
                "ch": championnat, "phase": _phase(r["date"]), "date": r["date"], "journee": r.get("journee"),
                "equipe": r["equipe"], "cle": f"{championnat}:{r['equipe']}", "feminine": bool(r.get("feminine")),
                "division": r.get("division_courte") or r.get("division") or "", "adversaire": r.get("adversaire") or "",
                "domicile": bool(r.get("domicile")), "n": n, "nb": len(ds),
                "nous": [j["licence"] for j in nous], "pts": [j.get("points") for j in nous],
                "eux": [[f"{j.get('prenom') or ''} {j.get('nom') or ''}".strip(), j.get("points")] for j in p.get("eux") or []],
                "gagne": p.get("gagne"), "sets": [s for s in p.get("sets") or [] if None not in s],
                "forfait": bool(p.get("forfait")) or len(nous) != 2 or len(p.get("eux") or []) != 2,
                "rencontre": r.get("score"), "bilan": bilan,
            })
    return doubles, joueurs, simples, divisions


def joue(d):
    """Double qui compte dans les statistiques : joué jusqu'au bout par deux paires complètes, résultat connu."""
    return d.get("gagne") is not None and not d.get("forfait")


def manches(d):
    sets = d.get("sets") or []
    return sum(a > b for a, b in sets), sum(b > a for a, b in sets)


def arrondi(x):
    """Arrondi habituel (12,5 → 13), comme Math.round de la page ; round() de Python arrondit au pair (12,5 → 12)."""
    return math.floor(x + 0.5)


def _cumul():
    return {"j": 0, "v": 0, "manches": [0, 0], "points": [0, 0], "belles": [0, 0], "perfs": 0, "adv": 0}


def _ajouter(s, d):
    g, p = manches(d)
    s["j"] += 1
    s["v"] += bool(d["gagne"])
    s["manches"][0] += g
    s["manches"][1] += p
    s["points"][0] += sum(a for a, _ in d["sets"])
    s["points"][1] += sum(b for _, b in d["sets"])
    if g + p == 5:
        s["belles"][0] += 1
        s["belles"][1] += bool(d["gagne"])
    pts_nous, pts_eux = sum(x or 0 for x in d["pts"]), sum((x[1] or 0) for x in d["eux"])
    s["perfs"] += bool(d["gagne"]) and pts_eux > pts_nous
    s["adv"] += pts_eux


def _fin(s):
    s["d"] = s["j"] - s["v"]
    s["pct"] = arrondi(100 * s["v"] / s["j"]) if s["j"] else None
    s["adv"] = arrondi(s["adv"] / s["j"]) if s["j"] else None
    return s


def _ordre(minimum):
    return lambda s: (s["j"] < minimum, -(s["v"] / s["j"] if s["j"] else 0), -s["v"],
                      -(s["manches"][0] - s["manches"][1]), -(s["points"][0] - s["points"][1]), -s["j"])


def points_club(doubles, simples):
    """Classement des points pour le club (voir plus haut) : [{licence, rang, points, simples [v, d], doubles [v, d],
    j, pct, equipes}], du premier au dernier. Doubles : tous ceux au résultat connu (un double gagné contre une paire
    incomplète rapporte aussi le point)."""
    res = {}
    def ligne(lic):
        return res.setdefault(lic, {"licence": lic, "simples": [0, 0], "doubles": [0, 0], "equipes": Counter()})
    for s in simples:
        x = ligne(s["lic"])
        x["simples"][0 if s["gagne"] else 1] += 1
        x["equipes"][s["cle"]] += 1
    for d in doubles:
        if d.get("gagne") is None:
            continue
        for lic in d["nous"]:
            x = ligne(lic)
            x["doubles"][0 if d["gagne"] else 1] += 1
            x["equipes"][d["cle"]] += 1
    for x in res.values():
        x["points"] = x["simples"][0] + x["doubles"][0]
        x["j"] = sum(x["simples"]) + sum(x["doubles"])
        x["pct"] = arrondi(100 * x["points"] / x["j"]) if x["j"] else None
        x["equipes"] = [c for c, _ in x["equipes"].most_common()]
    liste = sorted(res.values(), key=lambda x: (-x["points"], -(x["points"] / x["j"] if x["j"] else 0), -x["j"], x["licence"]))
    for i, x in enumerate(liste):
        avant = liste[i - 1] if i else None
        egal = avant and avant["points"] == x["points"] and avant["points"] * x["j"] == x["points"] * avant["j"]
        x["rang"] = avant["rang"] if egal else i + 1
    return liste


def statistiques(doubles, simples=()):
    """Paires, joueurs et équipes (voir plus haut) pour ces doubles ; points pour le club avec les simples."""
    jouees = [d for d in doubles if joue(d)]
    paires, joueurs, equipes = {}, {}, {}
    partenaires = defaultdict(Counter)        # licence -> {partenaire: doubles}
    gagnes_avec = defaultdict(Counter)        # licence -> {partenaire: victoires}
    for d in sorted(jouees, key=lambda d: (d["date"], d["cle"], d["n"])):
        cle = "|".join(sorted(d["nous"]))
        s = paires.setdefault(cle, {"joueurs": sorted(d["nous"]), **_cumul(), "equipes": Counter(), "dernier": ""})
        _ajouter(s, d)
        s["equipes"][d["cle"]] += 1
        s["dernier"] = d["date"]
        for i, lic in enumerate(d["nous"]):
            autre = d["nous"][1 - i]
            _ajouter(joueurs.setdefault(lic, {"licence": lic, **_cumul(), "equipes": Counter()}), d)
            joueurs[lic]["equipes"][d["cle"]] += 1
            partenaires[lic][autre] += 1
            gagnes_avec[lic][autre] += bool(d["gagne"])
        e = equipes.setdefault(d["cle"], {"cle": d["cle"], "ch": d["ch"], "equipe": d["equipe"], "feminine": d["feminine"],
                                          "libelle": libelle(d["cle"], d["division"]), "court": libelle(d["cle"], d["division"], True),
                                          **_cumul(), "par_double": {}, "paires": Counter(), "_paires": {}, "rencontres": {}})
        _ajouter(e, d)
        pd = e["par_double"].setdefault(str(d["n"]), [0, 0])
        pd[0] += bool(d["gagne"])
        pd[1] += 1
        e["paires"][cle] += 1
        _ajouter(e["_paires"].setdefault(cle, {"joueurs": sorted(d["nous"]), **_cumul()}), d)
        e["rencontres"][(d["date"], d["adversaire"])] = (tuple(d["bilan"]), tuple(d["rencontre"] or (0, 0)))
    for s in paires.values():
        _fin(s)
        s["equipes"] = [c for c, _ in s["equipes"].most_common()]
    for lic, s in joueurs.items():
        _fin(s)
        s["equipes"] = [c for c, _ in s["equipes"].most_common()]
        s["partenaires"] = len(partenaires[lic])
        s["meilleur_partenaire"] = max(partenaires[lic], key=lambda a: (gagnes_avec[lic][a], partenaires[lic][a], a)) if partenaires[lic] else None
    liste_paires = sorted(paires.values(), key=_ordre(MIN_PAIRE))
    for e in equipes.values():
        _fin(e)
        dans_l_equipe = sorted((_fin(x) for x in e.pop("_paires").values()), key=_ordre(MIN_PAIRE))  # dans cette équipe
        e["paire_la_plus_jouee"] = max(e["paires"], key=lambda c: (e["paires"][c], c))
        e["meilleure_paire"] = "|".join(dans_l_equipe[0]["joueurs"])
        e["paires"] = len(e["paires"])
        bilans = defaultdict(lambda: [0, 0, 0])   # doubles gagnés-perdus -> [rencontres gagnées, nulles, perdues]
        for (g, p), (sv, sd) in e["rencontres"].values():
            bilans[f"{g}-{p}"][0 if sv > sd else 1 if sv == sd else 2] += 1
        e["rencontres"] = dict(sorted(bilans.items(), key=lambda x: (-int(x[0].split("-")[0]), x[0])))
    ordre_eq = sorted(equipes.values(), key=lambda e: (ORDRE_CH.get(e["ch"], 9), e["feminine"], int("".join(c for c in e["equipe"] if c.isdigit()) or 0)))
    total = _cumul()
    for d in jouees:
        _ajouter(total, d)
    return {"total": _fin(total), "paires": liste_paires,
            "joueurs": sorted(joueurs.values(), key=_ordre(MIN_JOUEUR)), "equipes": ordre_eq,
            "points": points_club(doubles, simples)}


def donnees_doubles(sources, aujourdhui=None):
    """Données de la page : sources = [(championnat, données de recuperer_rencontres), ...] (France des deux phases
    de la saison, Paris, jeunes). Doubles triés par date, joueurs de Vaires, statistiques de toute la saison."""
    aujourdhui = aujourdhui or date.today()
    phase, saison = fftt.phase_et_saison(aujourdhui)
    doubles, joueurs, simples, divisions = [], {}, [], {}
    for ch, d in sources:
        ds, js, ss, dv = extraire(d, ch)
        doubles += ds
        simples += ss
        divisions.update(dv)
        for lic, j in js.items():
            if lic not in joueurs or j["date"] >= joueurs[lic]["date"]:
                joueurs[lic] = j
    vus = set()
    uniques = []
    for d in sorted(doubles, key=lambda d: (d["date"], d["cle"], d["n"])):  # une phase lue deux fois : une seule fois
        k = (d["date"], d["cle"], d["n"], tuple(d["nous"]))
        if k not in vus:
            vus.add(k)
            uniques.append(d)
    simples_uniques = list({(s["date"], s["cle"], s["i"]): s for s in sorted(simples, key=lambda s: (s["date"], s["cle"], s["i"]))}.values())
    return {"genere_le": datetime.now().isoformat(timespec="minutes"), "saison": saison, "phase": phase,
            "championnats": [ch for ch in CHAMPIONNATS if any(d["ch"] == ch for d in uniques + simples_uniques)],
            "min_paire": MIN_PAIRE, "min_joueur": MIN_JOUEUR,
            "libelles": {c: [libelle(c, dv), libelle(c, dv, True)] for c, dv in divisions.items()},
            "joueurs": {lic: {k: v for k, v in j.items() if k != "date"} for lic, j in joueurs.items()},
            "doubles": uniques, "simples": simples_uniques, "stats": statistiques(uniques, simples_uniques)}


def resume(donnees):
    t = donnees["stats"]["total"]
    return (f"{len(donnees['doubles'])} doubles ({t['j']} comptés : {t['v']} gagnés), {len(donnees['stats']['paires'])} paires, "
            f"{len(donnees['stats']['joueurs'])} joueurs, {len(donnees['stats']['equipes'])} équipes")
