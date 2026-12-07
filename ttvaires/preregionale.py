"""Onglet « Pré-régionale » de la page Clubs du 77 (06/12/2026) : ce qui attend Vaires 1 en phase 2.

Demande : « un onglet pré-régionale qui analyse les compos des clubs qui jouent en pré-régionale 77, afin de voir ce
qui attend l'équipe 1 de Vaires qui devrait jouer en pré-régionale en phase 2 ; et de la même façon les clubs qui
sont en D1 comme Vaires 1 et qui sont dans les autres poules ».

Pour chaque poule masculine de pré-régionale (PR) et de départementale 1 (D1) où joue un club du 77 (poules lues
par departement.equipes_et_poules) : ses rencontres et leurs feuilles de match (API de la FFTT, les mêmes requêtes
que pour les adversaires de Vaires : feuilles gardées en cache une fois la rencontre passée), le classement de la
poule (adversaires.classement_poule) et, pour chaque équipe, qui a joué à chaque journée. Chaque joueur aligné a
ses points sur la dernière feuille, ses points mensuels (liste des licenciés de son club) et, quand ils sont connus,
ses points virtuels (departement.virtuels_des_joueurs).

Force d'une équipe : la « composition type » (les 4 joueurs les plus souvent alignés, à égalité les mieux classés)
et la moyenne de leurs points actuels (mensuels, sinon ceux de la feuille) ; aussi la moyenne des joueurs alignés à
chaque rencontre (points des feuilles) et la plus forte composition alignée. La poule de Vaires 1 est gardée pour
servir de repère (« vaires ») : elle est déjà détaillée dans la page des adversaires.
"""

import re
from collections import Counter
from datetime import date

from . import fftt
from .reseau import JOUR, ErreurReseau

NIVEAUX = ("PR", "D1")      # pré-régionale, puis départementale 1 (là où joue Vaires 1 en phase 1)
JOUEURS_PAR_EQUIPE = 4


def poules_suivies(poules, numero_club):
    """Poules masculines de PR et de D1, PR d'abord ; la poule où joue une équipe de Vaires est marquée."""
    garde = [p for p in poules if p.get("id") and not p.get("feminin") and p.get("niveau") in NIVEAUX]
    for p in garde:
        p["vaires"] = any(e.get("club") == numero_club for e in p.get("equipes", []))
    return sorted(garde, key=lambda p: (NIVEAUX.index(p["niveau"]), p["vaires"], str(p.get("nom") or ""), str(p["id"])))


def _moyenne(valeurs):
    v = [x for x in valeurs if x]
    return round(sum(v) / len(v)) if v else None


def compositions(rencontres, detail):
    """Pour chaque équipe de la poule : {nom: {"club", "compos": [...], "joueurs": {licence: joueur de la feuille}}}."""
    equipes = {}
    for r in rencontres:
        d = detail.get(r["id"])
        for cote, autre in (("home", "away"), ("away", "home")):
            t = fftt.equipe(r, f"{cote}Opponent")
            if not t.get("name"):
                continue
            e = equipes.setdefault(t["name"], {"club": fftt.club_de(t)[0], "compos": [], "joueurs": {}})
            if not d:
                continue
            ids, pts = [], []
            for ligne in d.get(f"{cote}SheetMatches") or []:
                j = fftt.joueur(ligne.get("player") or {})
                if not j["licence"] or j["licence"] in ids:
                    continue
                ids.append(j["licence"])
                pts.append(j["points"])
                vu = e["joueurs"].setdefault(j["licence"], {"nom": f"{j['nom_famille']} {j['prenom']}".strip(), "feuille": j["points"],
                                                           "derniere": ""})
                if d["date"][:10] >= vu["derniere"]:  # points de la feuille la plus récente
                    vu["feuille"], vu["derniere"] = j["points"], d["date"][:10]
            pour, contre = d.get(f"{cote}GamePoints"), d.get(f"{autre}GamePoints")
            e["compos"].append({"j": (d.get("day") or r.get("day") or {}).get("position"), "date": d["date"][:10],
                                "contre": fftt.equipe(r, f"{autre}Opponent").get("name"), "dom": cote == "home",
                                "score": [pour, contre] if pour is not None and contre is not None else None,
                                "ids": ids, "pts": pts})
    for e in equipes.values():
        e["compos"].sort(key=lambda c: (c["j"] or 0, c["date"]))
    return equipes


def analyse_equipe(e, actuels):
    """Joueurs alignés (le plus souvent alignés d'abord), composition type et moyennes d'une équipe.
    actuels : {licence: (points mensuels, [virtuels, progression...] ou None)}."""
    matchs = Counter(lic for c in e["compos"] for lic in c["ids"])

    def points_actuels(lic):
        mensuels, _ = actuels.get(lic, (None, None))
        return mensuels or e["joueurs"][lic]["feuille"] or 0

    ordre = sorted(matchs, key=lambda lic: (-matchs[lic], -points_actuels(lic), e["joueurs"][lic]["nom"]))
    index = {lic: i for i, lic in enumerate(ordre)}
    joueurs = []
    for lic in ordre:
        mensuels, virt = actuels.get(lic, (None, None))
        joueurs.append({"nom": e["joueurs"][lic]["nom"], "matchs": matchs[lic], "feuille": e["joueurs"][lic]["feuille"],
                        "mensuels": mensuels, "virt": round(virt[0]) if virt and virt[0] is not None else None,
                        "prog": round(virt[1]) if virt and virt[1] is not None else None})
    type_ = ordre[:JOUEURS_PAR_EQUIPE]
    moyennes = [_moyenne(c["pts"]) for c in e["compos"] if c["pts"]]
    return {
        "joueurs": joueurs,
        "compos": [{"j": c["j"], "date": c["date"], "contre": c["contre"], "dom": c["dom"], "score": c["score"],
                    "joueurs": [index[lic] for lic in c["ids"]], "pts": c["pts"]} for c in e["compos"]],
        "type": [index[lic] for lic in type_],
        "moy_type": _moyenne(points_actuels(lic) for lic in type_),
        "moy_feuilles": _moyenne(moyennes),
        "max_feuilles": max((m for m in moyennes if m), default=None),
    }


STATUTS = {"monte": "Monte", "maintien": "Maintien", "indecis": "Indécis", "descend": "Descend"}


def statuts(poule, restes=None):
    """Statut de chaque équipe à la fin de la phase (règlement du comité 77, article 5.1), d'après les points encore
    possibles : chaque rencontre à jouer rapporte de 1 (défaite) à 3 points (victoire). Égalité possible = indécis
    (le départage n'est pas simulé). Pré-régionale : « descend » si elle finira dernière à coup sûr, « monte » (en R3,
    selon la décision de la ligue) si elle finira première à coup sûr, « indecis » si elle peut encore finir dernière
    ou si elle finira avant-dernière à coup sûr (d'autres descentes que le dernier dépendent de la ligue), sinon
    « maintien ». D1 : « monte »
    (en PR) si elle finira première à coup sûr, « indecis » si elle peut encore finir première, sinon rien.
    restes : {nom: (rencontres à jouer, points d'exemption à venir)} d'après le calendrier réel (montees.a_jouer ;
    07/12/2026 : à 7 équipes, 6 rencontres par équipe et une exemption) ; sans calendrier, chaque équipe rencontre les
    autres une fois. Renvoie {nom de l'équipe: statut ou None}."""
    equipes = poule["equipes"]
    n = len(equipes)
    if restes is None:
        restes = {e["nom"]: (max(0, n - 1 - (e.get("joues") or 0)), 0) for e in equipes}
    fini = not any(r or b for r, b in restes.values())
    bornes = {}
    for e in equipes:
        r, b = restes[e["nom"]]
        bornes[e["nom"]] = ((e.get("points") or 0) + b + r, (e.get("points") or 0) + b + 3 * r)
    res = {}
    for a in equipes:
        autres = [b for b in equipes if b is not a]
        if fini:  # classement définitif (départage compris)
            dessous = sum(1 for b in autres if (b.get("rang") or 0) > (a.get("rang") or 0))
            dessus = sum(1 for b in autres if (b.get("rang") or 0) < (a.get("rang") or 0))
            peut_premier = dessus == 0
        else:
            dessous = sum(1 for b in autres if bornes[b["nom"]][1] < bornes[a["nom"]][0])   # finiront derrière à coup sûr
            dessus = sum(1 for b in autres if bornes[b["nom"]][0] > bornes[a["nom"]][1])    # finiront devant à coup sûr
            peut_premier = dessus == 0
        if not (a.get("joues") or fini):
            res[a["nom"]] = None if poule["niveau"] == "D1" else "indecis"
        elif poule["niveau"] == "PR":
            res[a["nom"]] = ("descend" if dessus == n - 1 else "monte" if dessous == n - 1
                             else "indecis" if dessous == 0 or (dessous == 1 and dessus == n - 2) else "maintien")
        else:
            res[a["nom"]] = "monte" if dessous == n - 1 else "indecis" if peut_premier else None
    return res


ABREVIATIONS = [(r"\bTENNIS\s+DE\s+TABLE\b", "TT"), (r"\bTENNIS\s+TABLE\b", "TT"), (r"\bPING\s*PONG\b", "PP"),
                (r"\bASSOCIATION\b", "A."), (r"\bSPORTIVE?S?\b", "S."), (r"\bCLUB\b", "C."), (r"\bSAINTE?\b", "St"),
                (r"\s*-\s*", "-"), (r"\s+", " ")]


SIGLES = {"TT", "ATT", "CTT", "ASTT", "STT", "SMTT", "TTC", "US", "CS", "AS", "ES", "AP", "EP", "UMS", "USM", "COMT", "AJ", "OC"}


def nom_court(nom, longueur=15):
    """Nom d'équipe sur une ligne de téléphone, numéro toujours gardé : « TENNIS DE TABLE » → « TT »... ; trop long, sans
    le sigle du club (« VILLEPARISIS TT 1 » → « VILLEPARISIS 1 »), sinon coupé avant le numéro."""
    m = re.match(r"^(.*?)\s*(\(?\d+\)?)?$", (nom or "").strip())
    base, num = m.group(1), (m.group(2) or "").strip("()")
    for motif, court in ABREVIATIONS:
        base = re.sub(motif, court, base, flags=re.I).strip()
    place = longueur - len(num) - (1 if num else 0)
    mots = base.split(" ")
    while len(" ".join(mots)) > place and any(x.upper() in SIGLES for x in mots[1:]) and len(mots) > 1:
        i = max(k for k, x in enumerate(mots) if k > 0 and x.upper() in SIGLES)   # le dernier sigle d'abord
        del mots[i]
    if len(" ".join(mots)) > place and mots[0].upper() in SIGLES and len(mots) > 1:
        del mots[0]
    base = " ".join(mots)
    if len(base) > place:
        base = base[:place - 1].rstrip(" .-/'") + "."
    return f"{base} {num}".strip()


def _points(j, virtuel=False):
    """Points d'un joueur : mensuels (sinon ceux de la dernière feuille) ; virtuel : ses points virtuels quand ils sont
    connus (06/12/2026 : le classement officiel de la phase 2 sera le dernier classement virtuel de la phase 1)."""
    if virtuel and j.get("virt") is not None:
        return j["virt"]
    return j.get("mensuels") or j.get("feuille")


def classements(e, virtuel=False):
    """Classements (points // 100, 5 au moins) des joueurs de la composition type, du mieux classé au moins bien classé."""
    pts = [_points(e["joueurs"][i], virtuel) for i in e["type"]]
    return sorted((max(5, int(p) // 100) for p in pts if p), reverse=True)


def _moyenne_type(e, virtuel=False):
    pts = [_points(e["joueurs"][i], virtuel) for i in e["type"]]
    return _moyenne(pts)


def niveau(poules):
    """Le niveau en pré-régionale en phase 2 (06/12/2026, demande : « chelles 4 (moy 1380) PR : 14 - 12 - 11 - 11 ») :
    toutes les équipes de PR de la phase 1 avec leur statut, et les équipes de D1 qui devraient monter (première de leur
    poule à coup sûr, ou qui peuvent encore l'être), Vaires 1 toujours ; une ligne par équipe, de la plus forte à la
    moins forte (moyenne des points de la composition type)."""
    lignes = []
    for p in poules:
        for e in p["equipes"]:
            if p["niveau"] == "PR" or e.get("statut") or e.get("vaires"):
                lignes.append({"nom": e["nom"], "court": nom_court(e["nom"]), "poule": p["id"], "niveau": p["niveau"], "poule_nom": p["nom"], "rang": e.get("rang"),
                               "moy": e.get("moy_type"), "clts": classements(e), "statut": e.get("statut"), "vaires": e.get("vaires", False),
                               # En points virtuels (06/12/2026) : le classement officiel de la phase 2
                               "moy_virt": _moyenne_type(e, True), "clts_virt": classements(e, True),
                               "sans_virt": sum(1 for i in e["type"] if e["joueurs"][i].get("virt") is None)})
    return sorted(lignes, key=lambda x: (x["moy"] is None, -(x["moy"] or 0), x["nom"]))


def analyser(client, poules, joueurs_par_club, virtuels, numero_club, aujourdhui=None):
    """Poules de PR et de D1 (departement.equipes_et_poules), leurs classements et les compositions de leurs équipes.
    joueurs_par_club : {numéro: [joueur de la liste des licenciés]} ; virtuels : {licence: [virtuels, progression...]}."""
    from .adversaires import classement_poule

    aujourdhui = aujourdhui or date.today()
    suivies = poules_suivies(list(poules.values()) if isinstance(poules, dict) else poules, numero_club)
    if not suivies:
        return None
    print(f"  pré-régionale et D1 : {len(suivies)} poules (rencontres et feuilles de match, API FFTT)", flush=True)
    rencontres, infos, erreurs = {}, {}, []
    for p in suivies:
        try:
            rencontres[p["id"]] = fftt.rencontres_poule(client, p["id"], ttl=JOUR)
            infos[p["id"]] = fftt.lire(client, f"/pools/{p['id']}", ttl=7 * JOUR)
        except ErreurReseau as e:
            print(f"  ! poule {p['id']} : {e}", flush=True)
            erreurs.append(p["id"])
    detail = fftt.details(client, [r for rs in rencontres.values() for r in rs], aujourdhui.isoformat())
    actuels = {j["licence"]: (j["points"], virtuels.get(j["licence"]))
               for js in joueurs_par_club.values() for j in js if j.get("licence") and not j.get("loisir")}
    sortie = []
    for p in suivies:
        if p["id"] not in rencontres:
            continue
        rs = rencontres[p["id"]]
        cl = classement_poule(infos[p["id"]], rs, detail)
        par_nom = compositions(rs, detail)
        equipes = []
        for ligne in cl:
            e = par_nom.get(ligne["libelle"], {"club": ligne["club"], "compos": [], "joueurs": {}})
            equipes.append({"nom": ligne["libelle"], "club": ligne["club"] or e["club"], "rang": ligne.get("rang"),
                            "points": ligne["points"], "joues": ligne["joues"], "v": ligne["v"], "n": ligne["n"], "d": ligne["d"],
                            "departage": ligne.get("departage"), "vaires": (ligne["club"] or e["club"]) == numero_club,
                            **analyse_equipe(e, actuels)})
        jouees = sorted({c["j"] for e in equipes for c in e["compos"] if c["j"]})
        poule = {"id": p["id"], "division": p["division"], "niveau": p["niveau"], "nom": p.get("nom") or "",
                 "vaires": p["vaires"], "journees": len(jouees), "equipes": equipes}
        for e in equipes:
            e["statut"] = None
        if jouees:
            from .montees import a_jouer
            restes = a_jouer(cl, rs, detail, any(l.get("regle") == "cd77" for l in cl))
            st = statuts(poule, restes)
            for e in equipes:
                e["statut"] = st[e["nom"]]
        sortie.append(poule)
    nb_feuilles = sum(len(e["compos"]) for p in sortie for e in p["equipes"]) // 2
    print(f"  pré-régionale et D1 : {sum(len(p['equipes']) for p in sortie)} équipes, {nb_feuilles} feuilles de match"
          + (f" ; {len(erreurs)} poule(s) non lue(s) : relancer" if erreurs else ""), flush=True)
    return {"niveaux": list(NIVEAUX), "poules": sortie, "niveau": niveau(sortie), "statuts": STATUTS, "erreurs": len(erreurs)}
