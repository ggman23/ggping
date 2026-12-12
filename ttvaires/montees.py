"""Montées et descentes de tous les clubs du 77 (06/12/2026) : pour chaque club, la division de chacune de ses équipes
et ce qui l'attend à la fin de la phase, d'après le classement de sa poule et les points encore possibles.

Demande : « un tableau récapitulatif de tous les clubs du 77, de voir dans quelles divisions sont leurs équipes (de 1 à
20 équipes : Lognes en a beaucoup), et de voir à l'instant T ce qui va se passer pour eux : vert clair, bien parti pour
monter ; vert plein, sûr de monter ; jaune, ne peut plus monter mais sûr de se maintenir ; rouge, sûr de descendre ;
orange, pas encore sûr de se maintenir » ; plus une image pour téléphone, et une pour les équipes féminines.

Classement de chaque poule où joue un club du 77 (departement.equipes_et_poules) : ses rencontres et leurs résultats
(API de la FFTT : les scores de la liste des rencontres quand elle les donne, sinon la feuille de match, gardée en
cache une fois la rencontre passée), puis adversaires.classement_poule.

Devenir d'une équipe (chaque rencontre à jouer rapporte de 1 à 3 points ; une égalité possible compte comme possible,
le départage n'est pas simulé) :
- divisions du comité 77 (PR à D5, article 5.1) : le 1er de chaque poule monte, le dernier descend s'il existe une
  division en dessous, d'autres descentes selon les montées (l'avant-dernier n'est pas sûr de se maintenir) ;
- régionale de la ligue d'Île-de-France (R1, R2, R3, PN ; « Dispositions communes du championnat régional », version
  du 06/07/2025, tableaux des montées et descentes ; 06/12/2026) : le 1er monte (en PN messieurs, le 1er et le 2e : 4
  montées en N3 pour 2 poules), le 7e et le 8e descendent (dans une poule de 7, le 7e) ; des 7es peuvent être maintenus
  ou des 6es descendre selon les descentes de N3 : le 6e n'est pas sûr de se maintenir ;
- nationale 2 et 3 messieurs (règlements sportifs fédéraux, II.402 et II.403, 12/12/2026) : le 1er monte, le 7e et le
  8e descendent ; ailleurs en nationale : mêmes règles que le comité 77, c'est une estimation.
"""

from datetime import date

from . import fftt
from .reseau import JOUR, ErreurReseau

# Du meilleur au moins bon : sûr de monter, en tête (pas encore sûr), peut encore monter, peut monter ou descendre,
# maintien assuré, pas encore sûr du maintien, sûr de descendre ; inconnu : pas de classement.
DEVENIRS = {"monte": "sûr de monter", "bien_parti": "en tête, bien parti pour monter", "peut_monter": "peut encore monter",
            "ouvert": "peut encore monter ou descendre", "maintien": "maintien assuré", "risque": "pas encore sûr de se maintenir",
            "relegable": "finira 7e ou 8e : descend, sauf si la ligue maintient des 7es",
            "descend": "sûr de descendre", "inconnu": "classement pas encore connu"}


REGIONALES = ("PN", "R1", "R2", "R3", "R4")
NATIONALES_7_8 = ("N2", "N3")   # messieurs : le 7e et le 8e descendent (règlements fédéraux II.402, II.403)


def places(niveau, feminin, n):
    """(montées, descentes) d'une poule de n équipes : voir plus haut (régionale de la ligue, nationale 2 et 3
    messieurs, sinon comité 77)."""
    if niveau in REGIONALES:
        return (2 if niveau == "PN" and not feminin else 1), max(1, n - 6)
    if niveau in NATIONALES_7_8 and not feminin:
        return 1, max(1, n - 6)
    return 1, 1


def a_jouer(lignes, rencontres, detail, cd77=False):
    """Ce qui reste à chaque équipe d'une poule, d'après son calendrier réel : {nom: (rencontres à jouer, points
    d'exemption à venir)}. 07/12/2026 : à 7 équipes, il y a 7 journées mais 6 rencontres par équipe, l'exemption
    n'est pas une rencontre (le calcul en comptait une de trop). Une rencontre sans résultat connu (à venir, reportée
    ou pas encore saisie) reste à jouer. En poule impaire, chaque équipe est exempte une fois ; dans les poules du
    comité 77, l'exempte marque les 3 points de la victoire (article 5.2) : des points sûrs ; ailleurs, rien."""
    restes = {e["libelle"]: 0 for e in lignes}
    for r in rencontres:
        if detail.get(r["id"]):
            continue
        noms = [fftt.equipe(r, c).get("name") for c in ("homeOpponent", "awayOpponent")]
        if all(noms):
            for nom in noms:
                if nom in restes:
                    restes[nom] += 1
    exemptions = 1 if len(lignes) % 2 else 0
    return {e["libelle"]: (restes[e["libelle"]], 3 * max(0, exemptions - (e.get("exempt") or 0)) if cd77 else 0) for e in lignes}


def devenirs(lignes, a_division_inferieure=True, montees=1, descentes=1, restes=None, maintien_ligue=False):
    """{nom de l'équipe: devenir} d'après le classement d'une poule (adversaires.classement_poule : rang, points, joues).
    montees : places qui montent (les premières) ; descentes : places qui descendent (les dernières) ; restes :
    a_jouer(...) (sans calendrier : chaque équipe rencontre les autres une fois, sans points d'exemption) ;
    maintien_ligue : des équipes dans les places qui descendent peuvent être maintenues (régionale : les meilleurs 7es,
    selon les descentes de N3), sauf la dernière : « relegable » au lieu de « descend »."""
    n = len(lignes)
    if restes is None:
        restes = {e["libelle"]: (max(0, n - 1 - (e.get("joues") or 0)), 0) for e in lignes}
    fini = not any(r or b for r, b in restes.values())
    bornes = {}
    for e in lignes:
        r, b = restes[e["libelle"]]
        bornes[e["libelle"]] = ((e.get("points") or 0) + b + r, (e.get("points") or 0) + b + 3 * r)
    res = {}
    for a in lignes:
        autres = [b for b in lignes if b is not a]
        if not a.get("joues") and not fini:
            res[a["libelle"]] = "inconnu"
            continue
        if fini:  # classement définitif (départage compris)
            dessous = sum(1 for b in autres if (b.get("rang") or 0) > (a.get("rang") or 0))
            dessus = sum(1 for b in autres if (b.get("rang") or 0) < (a.get("rang") or 0))
        else:
            dessous = sum(1 for b in autres if bornes[b["libelle"]][1] < bornes[a["libelle"]][0])   # derrière à coup sûr
            dessus = sum(1 for b in autres if bornes[b["libelle"]][0] > bornes[a["libelle"]][1])    # devant à coup sûr
        sur_premier, peut_premier = dessous >= n - montees, dessus <= montees - 1
        sur_dernier = a_division_inferieure and dessus >= n - descentes
        maintenable = sur_dernier and maintien_ligue and dessus < n - 1     # 7e possible : la ligue peut la maintenir
        # risque : peut encore finir dans les places qui descendent, ou finira juste au-dessus (d'autres descentes
        # selon les montées)
        risque = a_division_inferieure and (dessous <= descentes - 1 or (dessous == descentes and dessus == n - descentes - 1))
        res[a["libelle"]] = ("monte" if sur_premier else "relegable" if maintenable else "descend" if sur_dernier
                             else "ouvert" if peut_premier and risque
                             else "bien_parti" if (a.get("rang") or 99) <= montees else "peut_monter" if peut_premier
                             else "risque" if risque else "maintien")
    return res


def classements(client, poules, aujourdhui=None):
    """Classement de chaque poule (adversaires.classement_poule) : {id de poule: lignes}. Les scores de la liste des
    rencontres servent quand elle les donne ; sinon la feuille de match de chaque rencontre jouée."""
    from .adversaires import classement_poule

    aujourdhui = aujourdhui or date.today()
    rencontres, infos, erreurs = {}, {}, 0
    for p in poules:
        try:
            rencontres[p["id"]] = fftt.rencontres_poule(client, p["id"], ttl=JOUR)
            infos[p["id"]] = fftt.lire(client, f"/pools/{p['id']}", ttl=7 * JOUR)
        except ErreurReseau as e:
            print(f"  ! poule {p['id']} : {e}", flush=True)
            erreurs += 1
    toutes = [r for rs in rencontres.values() for r in rs]
    dans_la_liste = {r["id"]: r for r in toutes if r.get("homeGamePoints") is not None and r.get("homePoints") is not None}
    a_lire = [r for r in toutes if r["id"] not in dans_la_liste]
    detail = {**fftt.details(client, a_lire, aujourdhui.isoformat()), **dans_la_liste} if a_lire else dict(dans_la_liste)
    print(f"  montées et descentes : {len(rencontres)} poules, {len(toutes)} rencontres ({len(dans_la_liste)} scores lus dans la "
          f"liste, {len(a_lire)} feuilles de match demandées)" + (f" ; {erreurs} poule(s) non lue(s) : relancer" if erreurs else ""),
          flush=True)
    return {pid: classement_poule(infos[pid], rs, detail) for pid, rs in rencontres.items()}, rencontres, detail


def prochains(rencontres, detail, aujourdhui):
    """Prochain match de chaque équipe d'une poule (pas encore joué) : {nom: {"contre", "date", "dom"}}."""
    res = {}
    for r in sorted(rencontres, key=lambda x: (x["date"], x["id"])):
        if detail.get(r["id"]) or r["date"][:10] < aujourdhui.isoformat():
            continue
        dom, ext = fftt.equipe(r, "homeOpponent").get("name"), fftt.equipe(r, "awayOpponent").get("name")
        for nom, contre, chez_soi in ((dom, ext, True), (ext, dom, False)):
            if nom and contre and nom not in res:
                res[nom] = {"contre": contre, "date": r["date"][:10], "dom": chez_soi}
    return res


def resultats(rencontres, detail):
    """Résultats des rencontres jouées d'une poule (départager des égalités : la ligue regarde d'abord les rencontres
    entre les équipes à égalité) : [[date, reçoit, se déplace, points-parties de chacune, points de chacune], ...]."""
    res = []
    for r in sorted(rencontres, key=lambda x: (x["date"], x["id"])):
        d = detail.get(r["id"])
        if not d:
            continue
        noms = [fftt.equipe(d, f"{c}Opponent").get("name") for c in ("home", "away")]
        res.append([r["date"][:10], *noms, d.get("homeGamePoints") or 0, d.get("awayGamePoints") or 0,
                    d.get("homePoints") or 0, d.get("awayPoints") or 0])
    return res


def analyser(client, poules, rang_niveau, aujourdhui=None, resultats_poules=None, seulement=None):
    """Devenir de chaque équipe des poules du 77 : {(id de poule, nom de l'équipe): {"devenir", "rang", "points", "joues"}}.
    poules : celles de departement.equipes_et_poules ; rang_niveau : rang d'une division (0 la plus haute). La division
    la plus basse (masculine ou féminine) n'a pas de descente. resultats_poules : dictionnaire rempli avec les résultats
    des rencontres jouées de chaque poule ({id de poule: resultats(...)}). seulement : identifiants des seules poules à
    lire (suivi de la R3, suivi_r3.py) ; la division la plus basse reste celle de toutes les poules."""
    poules = [p for p in (poules.values() if isinstance(poules, dict) else poules) if p.get("id")]
    plus_basse = {f: max((rang_niveau(p["niveau"]) for p in poules if p.get("feminin") == f and p.get("niveau")), default=None)
                  for f in (False, True)}
    if seulement is not None:
        poules = [p for p in poules if p["id"] in seulement]
    if not poules:
        return {}
    aujourdhui = aujourdhui or date.today()
    cl, rencontres, detail = classements(client, poules, aujourdhui)
    res = {}
    for p in poules:
        lignes = cl.get(p["id"])
        if not lignes:
            continue
        inferieure = not (p.get("niveau") and rang_niveau(p["niveau"]) >= (plus_basse[bool(p.get("feminin"))] or 0))
        suivants = prochains(rencontres.get(p["id"], []), detail, aujourdhui)
        if resultats_poules is not None:
            resultats_poules[p["id"]] = resultats(rencontres.get(p["id"], []), detail)
        haut, bas = places(p.get("niveau"), p.get("feminin"), len(lignes))
        cd77 = any(e.get("regle") == "cd77" for e in lignes)
        restes = a_jouer(lignes, rencontres.get(p["id"], []), detail, cd77)
        for nom, dev in devenirs(lignes, inferieure, haut, bas, restes, p.get("niveau") in REGIONALES and bas > 1).items():
            ligne = next(e for e in lignes if e["libelle"] == nom)
            # Points-parties (06/12/2026 : départager deux 2es de poules différentes, article 5.3) et prochain match
            res[(p["id"], nom)] = {"devenir": dev, "rang": ligne.get("rang"), "points": ligne.get("points"), "joues": ligne.get("joues"),
                                   "pg": ligne.get("pg"), "pp": ligne.get("pp"), "prochain": suivants.get(nom),
                                   # club (équipes d'Île-de-France en N3) ; manches et points-jeu : classement entre
                                   # poules de la ligue (article 15 : 6es et 7es de R3), 12/12/2026
                                   "club": ligne.get("club"), "sg": ligne.get("sg"), "sp": ligne.get("sp"),
                                   "pm": ligne.get("pm"), "pe": ligne.get("pe")}
    return res
