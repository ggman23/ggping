"""R3 : descentes des équipes du 77 et montée de Vaires 4 en D1 (12/12/2026).

Demande : « une rubrique dans le menu pour que cela mette à jour que les poules des 3 R3 qui nous intéressent pour
Vaires 4, ainsi la mise à jour sera plus rapide ». Choix « R3 et montée de Vaires 4 » de la mise à jour
(python -m ttvaires --r3) : seules sont relues les poules de R3 messieurs où joue un club du 77 et celles de la D2
messieurs, sans les joueurs ni les points virtuels (une vingtaine de poules : quelques secondes de lecture au lieu
de 10 minutes pour « Tout ») ; les mises à jour « Clubs du 77 » et « Tout » font la même image avec leurs propres
données, sans rien relire de plus.

Ce que la montée d'un 2e de D2 doit à la R3 (règlements de la ligue et du comité 77, voir montees.py) :
- R3 (ligue d'Île-de-France) : le 7e et le 8e de chaque poule descendent en pré-régionale (PR) ; la ligue peut
  maintenir jusqu'à 4 des meilleurs 7es (3 descentes de N3 en PN au plus) ou faire descendre des 6es (5 au moins) :
  connu seulement en fin de phase, c'est une réserve, pas un calcul ;
- comité 77 : 4 montées de PR en R3, le 1er de chaque poule monte au moins, le dernier descend au moins, et chaque
  division garde sa taille. Avec m descentes du 77 de R3, la D1 envoie ses 1ers en PR et reçoit ce que la PR rend :
  la D2 a (poules de D1 + 4 − m) montées, au moins une par poule ; les places en plus vont aux meilleurs 2es de D2
  (points, puis quotient des points-parties). Avec 6 poules de D1 et 6 de D2 : 4 − m meilleurs 2es montent, aucun
  dès 4 descentes.

Équipes du 77 en R3 : chaque fin de poule possible est essayée (victoire, nul ou défaite de chaque rencontre qui
reste, MAX_RESTES au plus) ; les égalités sont départagées par les rencontres entre équipes à égalité (points, puis
points-parties), comme le fait la ligue ; une égalité qui dépendrait du score exact d'une rencontre à venir (ou des manches) reste « à départager ». Une poule
terminée garde le classement calculé de la page (départage complet, adversaires.classement_poule).
"""

from collections import Counter
from datetime import date, datetime
from itertools import combinations, product

from . import montees

NIVEAU_R3, NIVEAU_SUIVI, NIVEAU_N3 = "R3", "D2", "N3"
LIGUE = "08"               # numéros des clubs d'Île-de-France (ligue 08)
POULES_N3 = POULES_R3 = 16 # nationale 3 messieurs (règlements fédéraux II.403.1) ; R3 de la ligue
# Organisations de l'API (filtre division.organization.identifier, comme « D77 » pour le comité) essayées pour trouver
# toutes les poules d'une division ; la réponse est vérifiée (nom de la division) : une valeur fausse ne trouve rien
ORGANISATIONS = {NIVEAU_N3: ("FED", "FFTT", "F"), NIVEAU_R3: ("L08",)}
MONTEES_PR_R3 = 4          # montées de PR en R3 pour le comité 77
MAX_RESTES = 8             # au-delà (début de phase), pas d'essai de toutes les fins de poule : 3^8 = 6 561 essais
POINTS = {"1": (3, 1), "N": (2, 2), "2": (1, 3)}   # victoire, nul, défaite : points de chaque équipe
STATUTS = {"descend": "descend", "en_jeu": "en jeu", "sauvee": "sauvée", "monte": "monte en R2"}
SIGLES = {"TT", "ATT", "CTT", "ASTT", "STT", "SMTT", "TTC", "US", "USM", "CS", "AS", "ES", "AP", "EP", "UMS", "COMT", "AJ",
          "OC", "CSTT", "USTT", "ASVTT", "AGSE", "ALTT", "SP", "USC", "JA", "CVTT", "ASM", "C", "VGA"}


def court(nom):
    """« LOGNES EP 7 » → « LOGNES 7 » : sans les sigles du club (le premier mot reste)."""
    mots = (nom or "").split()
    return " ".join(m for i, m in enumerate(mots) if i == 0 or m.upper() not in SIGLES) or (nom or "")


def a_suivre(poule, clubs_77):
    """Poules relues par le choix « R3 » : R3 messieurs avec un club du 77, et toutes les poules de D2 messieurs."""
    if poule.get("feminin") or not poule.get("id"):
        return False
    if poule.get("niveau") == NIVEAU_SUIVI:
        return True
    return poule.get("niveau") == NIVEAU_R3 and any(e.get("club") in clubs_77 for e in poule.get("equipes", []))


def places_en_plus(m, nb_poules):
    """Meilleurs 2es de D2 qui montent en plus des 1ers quand le 77 a m descentes de R3 (voir plus haut)."""
    return max(0, nb_poules.get("D1", 0) + MONTEES_PR_R3 - m - nb_poules.get(NIVEAU_SUIVI, 0))


# ---------------------------------------------------------------------------
# Fins de poule possibles
# ---------------------------------------------------------------------------

def restes(poule):
    """Rencontres qui restent (pas de résultat connu) : [{"dom", "ext", "date"}], l'équipe qui reçoit et la date
    d'après le prochain match de chaque équipe ; None si les résultats ne collent pas avec le classement."""
    noms = [e["nom"] for e in poule["equipes"]]
    jouees = {frozenset(r[1:3]) for r in poule.get("resultats", [])}
    if sum(e.get("joues") or 0 for e in poule["equipes"]) != 2 * len(poule.get("resultats", [])):
        return None
    sens = {}
    for e in poule["equipes"]:
        pr = e.get("prochain") or {}
        if pr.get("contre") in noms:
            dom, ext = (e["nom"], pr["contre"]) if pr.get("dom") else (pr["contre"], e["nom"])
            sens[frozenset((dom, ext))] = (dom, ext, pr.get("date"))
    res = []
    for a, b in combinations(sorted(noms), 2):
        if frozenset((a, b)) not in jouees:
            dom, ext, date = sens.get(frozenset((a, b)), (a, b, None))
            res.append({"dom": dom, "ext": ext, "date": date})
    return sorted(res, key=lambda r: (r["date"] or "9999", r["dom"]))


def _departage(groupe, rencontres):
    """Blocs du meilleur au moins bon ; un bloc de plusieurs équipes : égalité qu'on ne sait pas départager."""
    if len(groupe) == 1:
        return [groupe]
    g = set(groupe)
    entre = [r for r in rencontres if r[0] in g and r[1] in g]
    if len(entre) < len(groupe) * (len(groupe) - 1) // 2:
        return [groupe]
    for i in (2, 4):        # points des rencontres entre elles, puis points-parties de ces rencontres (quotient)
        if any(r[i] is None for r in entre):
            return [groupe]
        pour, contre = Counter(), Counter()
        for r in entre:
            pour[r[0]] += r[i]
            contre[r[0]] += r[i + 1]
            pour[r[1]] += r[i + 1]
            contre[r[1]] += r[i]
        valeur = {x: pour[x] if i == 2 else (pour[x] / contre[x] if contre[x] else float("inf")) for x in groupe}
        niveaux = sorted(set(valeur.values()), reverse=True)
        if len(niveaux) > 1:
            return [b for v in niveaux for b in _departage(sorted(x for x in groupe if valeur[x] == v), rencontres)]
    return [groupe]


def rangs(points, rencontres):
    """{équipe: (meilleur rang possible, moins bon)} : points, puis départage (rencontres : [(reçoit, se déplace,
    points de chacune, points-parties de chacune ou None)])."""
    res, pos = {}, 1
    for v in sorted(set(points.values()), reverse=True):
        for bloc in _departage(sorted(x for x in points if points[x] == v), rencontres):
            for x in bloc:
                res[x] = (pos, pos + len(bloc) - 1)
            pos += len(bloc)
    return res


def _verdict(rang, seuil):
    lo, hi = rang
    return "descend" if lo >= seuil else "sauvee" if hi < seuil else "?"


def fins_de_poule(poule):
    """(rencontres qui restent, {issues: {équipe: verdict}}) : verdict « descend » (finit dans les places qui
    descendent), « sauvee » ou « ? » (égalité qu'on ne sait pas départager) pour chaque fin de poule possible ;
    None si trop de rencontres restent ou si les résultats ne collent pas."""
    reste = restes(poule)
    if reste is None or len(reste) > MAX_RESTES:
        return None
    n = len(poule["equipes"])
    seuil = n - montees.places(poule.get("niveau"), poule.get("feminin"), n)[1] + 1     # 7 dans une poule de 8
    joues = [(r[1], r[2], r[5], r[6], r[3], r[4]) for r in poule.get("resultats", [])]
    totaux = Counter(r[4] + r[5] for r in joues)
    nul = totaux.most_common(1)[0][0] / 2 if totaux else 21     # 21-21 : 7 parties partout sur 14
    base = {e["nom"]: e.get("points") or 0 for e in poule["equipes"]}
    issues = {}
    for iss in product("1N2", repeat=len(reste)):
        pts, renc = dict(base), list(joues)
        for r, o in zip(reste, iss):
            pd, pe = POINTS[o]
            pts[r["dom"]] += pd
            pts[r["ext"]] += pe
            renc.append((r["dom"], r["ext"], pd, pe, *((nul, nul) if o == "N" else (None, None))))
        issues[iss] = {x: _verdict(rg, seuil) for x, rg in rangs(pts, renc).items()}
    return reste, issues


def _libelle(r, sorties):
    """Issues d'une rencontre en mots : {"1"} → « X gagne », {"1", "N"} → « Y ne gagne pas »..."""
    a, b = court(r["dom"]), court(r["ext"])
    s = set(sorties)
    return {frozenset("1"): f"{a} bat {b}", frozenset("2"): f"{b} bat {a}", frozenset("N"): f"nul {a} – {b}",
            frozenset("1N"): f"{b} ne gagne pas contre {a}", frozenset("2N"): f"{a} ne gagne pas contre {b}",
            frozenset("12"): f"pas de nul {a} – {b}"}.get(frozenset(s), "")


MOTS = {"sauvee": "sauvée", "descend": "descend", "?": "égalité à départager"}


def _phrase(verdicts, reste, fixes):
    """Verdict quand les rencontres de `fixes` ({indice: issue}) sont jouées : un mot s'il ne dépend plus de rien,
    sinon la rencontre qui décide (s'il n'y en a qu'une), sinon « dépend de plusieurs rencontres »."""
    cas = {iss: v for iss, v in verdicts.items() if all(iss[i] == o for i, o in fixes.items())}
    if len(set(cas.values())) == 1:
        return MOTS[next(iter(cas.values()))]
    for i, r in enumerate(reste):
        if i in fixes:
            continue
        par_issue = {o: {v for iss, v in cas.items() if iss[i] == o} for o in "1N2"}
        if all(len(v) == 1 for v in par_issue.values()):
            groupes = {}
            for o, v in par_issue.items():
                groupes.setdefault(next(iter(v)), []).append(o)
            if "sauvee" in groupes and len(groupes) == 2:
                autre = next(k for k in groupes if k != "sauvee")
                return f"sauvée si {_libelle(r, groupes['sauvee'])}, sinon {MOTS[autre]}"
            return " ; ".join(f"{MOTS[v]} si {_libelle(r, os)}" for v, os in groupes.items())
    return "dépend de plusieurs rencontres"


def conditions(nom, poule, fins):
    """Ce qu'il faut à une équipe en jeu : [(« Victoire », « sauvée »), ...] sur sa dernière rencontre, ou
    [(« Sans jouer », phrase)] si elle a fini ; [] si on ne sait pas le dire simplement."""
    if not fins:
        return []
    reste, issues = fins
    verdicts = {iss: v[nom] for iss, v in issues.items()}
    siens = [i for i, r in enumerate(reste) if nom in (r["dom"], r["ext"])]
    if not siens:
        return [("Sans jouer", _phrase(verdicts, reste, {}))]
    if len(siens) > 1:
        return []
    i = siens[0]
    dom = reste[i]["dom"] == nom
    return [(mot, _phrase(verdicts, reste, {i: o if dom else {"1": "2", "2": "1"}.get(o, o)}))
            for mot, o in (("Victoire", "1"), ("Nul", "N"), ("Défaite", "2"))]


# ---------------------------------------------------------------------------
# Analyse
# ---------------------------------------------------------------------------

def _statut_r3(e, poule, fins):
    """sauvee, en_jeu, descend (7e ou 8e : places qui descendent, avant ce que décidera la ligue) ou monte."""
    if e.get("devenir") == "monte":
        return "monte"
    if fins is None:   # trop tôt dans la phase : le devenir de la page (bornes de points)
        return {"descend": "descend", "relegable": "descend", "risque": "en_jeu", "ouvert": "en_jeu"}.get(e.get("devenir"), "sauvee")
    reste, issues = fins
    if not reste and e.get("rang"):    # poule finie : le classement de la page (départage complet)
        n = len(poule["equipes"])
        return "descend" if e["rang"] > n - montees.places(poule.get("niveau"), poule.get("feminin"), n)[1] else "sauvee"
    vus = {v[e["nom"]] for v in issues.values()}
    return "descend" if vus == {"descend"} else "sauvee" if vus == {"sauvee"} else "en_jeu"


def _quotient(e):
    return (e.get("pg") or 0) / e["pp"] if e.get("pp") else float("inf")


def place_sure(poule, e):
    """Le rang de l'équipe ne peut plus changer vers le bas : elle a tout joué et aucune équipe classée derrière ne peut
    la rattraper (3 points par rencontre qui reste ; une égalité possible compte comme possible)."""
    n = len(poule["equipes"])
    if (e.get("joues") or 0) < n - 1:
        return False
    return all((x.get("points") or 0) + 3 * max(0, n - 1 - (x.get("joues") or 0)) < (e.get("points") or 0)
               for x in poule["equipes"] if (x.get("rang") or 99) > (e.get("rang") or 99))


def rang_texte(n):
    return "1er" if n == 1 else f"{n}e" if n else "?"


def analyser(poules, nb_poules, genere_le=None, saison=None, phase=None):
    """poules : celles de la page Clubs du 77 (departement.lignes_des_poules), au moins la R3 messieurs et la D2 messieurs ;
    nb_poules : {niveau: nombre de poules messieurs} (PR, D1, D2). Renvoie les données de l'image et du résumé."""
    r3, equipes_77 = [], []
    for p in poules:
        if p.get("feminin") or p.get("niveau") != NIVEAU_R3 or not any(e.get("dans_le_77") for e in p["equipes"]):
            continue
        fins = fins_de_poule(p)
        lignes = []
        for e in sorted(p["equipes"], key=lambda e: (e.get("rang") or 99, e["nom"])):
            statut = _statut_r3(e, p, fins) if e.get("dans_le_77") else None
            ligne = {"nom": e["nom"], "court": court(e["nom"]), "rang": e.get("rang"), "points": e.get("points"),
                     "joues": e.get("joues"), "pg": e.get("pg"), "pp": e.get("pp"), "dans_le_77": bool(e.get("dans_le_77")),
                     "statut": statut, "conditions": conditions(e["nom"], p, fins) if statut == "en_jeu" else []}
            lignes.append(ligne)
            if statut:
                n = len(p["equipes"])
                bas = montees.places(p.get("niveau"), p.get("feminin"), n)[1]
                # 7e (la ligue peut maintenir des 7es) ou 6e (elle peut faire descendre des 6es) au classement actuel
                equipes_77.append({**ligne, "poule": p["nom"], "limite": e.get("rang") in (n - bas, n - bas + 1)})
        dates = [r[0] for r in p.get("resultats", [])]
        derniere = max(dates) if dates else None
        r3.append({"nom": p["nom"], "equipes": lignes, "en_jeu": any(x["statut"] == "en_jeu" for x in lignes),
                   "restes": fins[0] if fins else None, "date_derniers": derniere,
                   "derniers": [{"dom": r[1], "ext": r[2], "score": [r[3], r[4]]} for r in p.get("resultats", []) if r[0] == derniere]})
    r3.sort(key=lambda p: (not p["en_jeu"], int(p["nom"]) if str(p["nom"]).isdigit() else 99, str(p["nom"])))
    sures = [e for e in equipes_77 if e["statut"] == "descend"]
    en_jeu = [e for e in equipes_77 if e["statut"] == "en_jeu"]
    ligue = ajustement(poules, len(sures), len(en_jeu))

    # D2 : 1ers et 2es, classement des 2es
    d2 = [p for p in poules if not p.get("feminin") and p.get("niveau") == NIVEAU_SUIVI]
    deuxiemes = []
    for p in d2:
        for e in p["equipes"]:
            if e.get("rang") == 2:
                deuxiemes.append({"nom": e["nom"], "court": court(e["nom"]), "poule": p["nom"], "points": e.get("points"),
                                  "pg": e.get("pg"), "pp": e.get("pp"), "vaires": bool(e.get("vaires")), "fini": place_sure(p, e)})
    deuxiemes.sort(key=lambda x: (-(x["points"] or 0), -_quotient(x), x["nom"]))
    for i, x in enumerate(deuxiemes, 1):
        x["place"] = i
        x["seuil"] = seuil_descentes(i, nb_poules)
    verdicts = []
    for p in d2:
        for e in p["equipes"]:
            if e.get("vaires") and (e.get("rang") or 99) <= 2:
                verdicts.append(_verdict_vaires(e, p, deuxiemes, sures, en_jeu, nb_poules, equipes_77, ligue))
    return {"genere_le": genere_le or datetime.now().isoformat(timespec="minutes"), "saison": saison, "phase": phase,
            "r3": r3, "sures": sures, "en_jeu": en_jeu, "deuxiemes": deuxiemes, "verdicts": verdicts, "ligue": ligue,
            "nb_poules": {k: nb_poules.get(k, 0) for k in ("PR", "D1", NIVEAU_SUIVI)},
            "en_plus": {m: places_en_plus(m, nb_poules) for m in range(0, 7)}}


def seuil_descentes(place, nb_poules):
    """Descentes du 77 en R3 au plus pour que le 2e classé `place` parmi les 2es de D2 monte (-1 : jamais)."""
    return max((m for m in range(0, 9) if places_en_plus(m, nb_poules) >= place), default=-1)


def _verdict_vaires(e, poule, deuxiemes, sures, en_jeu, nb_poules, equipes_77=(), ligue=None):
    nom = court(e["nom"])
    nb_sures, nb_en_jeu = len(sures), len(en_jeu)
    fini = place_sure(poule, e)
    if e.get("rang") == 1:
        etat = "monte" if fini else "attente"
        return {"equipe": nom, "rang": 1, "etat": etat,
                "texte": f"{nom} finit 1re de sa poule de {NIVEAU_SUIVI} : monte en D1." if fini
                else f"{nom} est 1re de sa poule de {NIVEAU_SUIVI} pour l'instant : la 1re monte en D1."}
    soi = lambda x: (x["poule"], x["nom"]) == (poule["nom"], e["nom"])
    place = next((x["place"] for x in deuxiemes if soi(x)), None)
    egale = [x for x in deuxiemes if not soi(x) and x["points"] == e.get("points") and _quotient(x) == _quotient(e)]
    # au plus `seuil` descentes du 77 en R3 pour que la place `place` parmi les 2es monte
    seuil = seuil_descentes(place, nb_poules) if place else -1
    tete = f"{nom} est {'2e' if fini else '2e pour l’instant'} de sa poule, {_place(place)} des 2es de {NIVEAU_SUIVI}"
    if seuil < 0:
        etat, suite = "non", "aucune place en plus n'irait jusqu'à elle : elle ne monte pas."
    elif nb_sures + nb_en_jeu <= seuil:
        etat, suite = "monte", f"le 77 a au plus {nb_sures + nb_en_jeu} descente{'s' if nb_sures + nb_en_jeu > 1 else ''} de R3 : elle monte en D1."
    elif nb_sures > seuil:
        etat, suite = "non", f"le 77 a déjà {nb_sures} descentes sûres de R3 (il en faudrait {seuil} au plus) : elle ne monte pas."
    else:
        sauver = nb_sures + nb_en_jeu - seuil
        etat = "attente"
        noms = [x["court"] for x in en_jeu]
        liste = noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]
        il_faut = (f"il faut que {liste} se sauve{'nt' if nb_en_jeu > 1 else ''}" if sauver == nb_en_jeu
                   else f"il faut qu'au moins {sauver} de ces {nb_en_jeu} équipes se sauvent ({liste})")
        suite = (f"elle monte si le 77 n'a pas plus de {seuil} descente{'s' if seuil > 1 else ''} de R3. Aujourd'hui : "
                 f"{nb_sures} sûre{'s' if nb_sures > 1 else ''} et {nb_en_jeu} en jeu ; {il_faut}.")
    # Ajustement de la ligue en fin de phase, selon les descentes de N3 en PN (toute l'Île-de-France ; tableau des
    # montées et descentes, 12/12/2026) : 3 ou moins, de 1 à 4 des meilleurs 7es de R3 sont maintenus ; 5 ou plus, de 1
    # à 4 des moins bons 6es de R3 (classement inter-poules : points, puis quotient des points-parties) descendent aussi.
    septiemes = [x["court"] for x in sures if x["limite"]]
    sixiemes = [x["court"] for x in equipes_77 if x["statut"] == "sauvee" and x["limite"]]
    max_n3 = None
    if ligue and ligue["complet"] and seuil >= 0:   # N3 et R3 lues en entier : l'ajustement est calculé
        etat, suite = _verdict_ligue(ligue, seuil)
        septiemes = sixiemes = []
    elif ligue and ligue["r3_complet"] and seuil >= 0 and etat == "monte":   # R3 entière, N3 pas lue
        etat, suite, max_n3 = _verdict_sans_n3(ligue, seuil, suite)
        sixiemes = []
    elif ligue:
        suite += f" (N3 : {ligue['n3_poules']} poules sur {POULES_N3} lues, R3 : {ligue['r3_poules']} sur {POULES_R3})"
    if etat == "monte" and sixiemes and nb_sures + nb_en_jeu + len(sixiemes) > seuil:
        etat = "reserve"
        suite = (suite[:-1] + ", sauf si 5 équipes d'Île-de-France ou plus descendent de N3 en PN : la ligue ferait alors "
                 "descendre en plus les moins bons 6es de R3 (un par descente de N3 au-delà de 4), et "
                 + ", ".join(sixiemes) + " (6e) pourrait en être. Connu en fin de phase.")
    if etat in ("non", "attente") and septiemes and seuil >= 0:   # maintien de 7es : ne peut qu'aider
        suite += (" Réserve : si 3 équipes ou moins descendent de N3 en PN, la ligue maintient de 1 à 4 des meilleurs 7es "
                  "de R3 : " + ", ".join(septiemes) + " pourrai" + ("ent" if len(septiemes) > 1 else "t") + " en être.")
    reserve = (" Égalité de points et de quotient avec " + ", ".join(x["court"] for x in egale) + " : départage à vérifier."
               if egale else "") + ("" if fini and all(x["fini"] for x in deuxiemes) else " Classement des 2es pas encore définitif.")
    return {"equipe": nom, "rang": 2, "place": place, "seuil": seuil, "etat": etat, "texte": f"{tete} : {suite}{reserve}",
            "max_n3": max_n3}


def _verdict_sans_n3(ligue, seuil, suite):
    """R3 lue en entier mais pas la N3 : jusqu'à combien de descentes de N3 en PN la place reste (état, texte, nombre)."""
    sc = ligue["scenarios"]
    maxi = -1
    for n in range(0, 9):
        if sc[n]["m_max"] > seuil:
            break
        maxi = n
    if maxi == 8:
        return "monte", suite, None
    six = [x for x in ligue["sixiemes"] if x["dans_le_77"]]
    qui = (f" {six[0]['court']} est la {_ordinal(six[0]['place'])}moins bonne des {len(ligue['sixiemes'])} 6es de R3"
           f"{'' if ligue['r3_fini'] else ' (provisoire)'} : elle descendrait à partir de {3 + six[0]['place'] + 1} descentes de N3."
           if six else "")
    return ("reserve", suite[:-1] + f", si au plus {maxi} équipes d'Île-de-France descendent de N3 en PN (au-delà de 4, la ligue fait "
            f"descendre les moins bons 6es de R3).{qui} Le nombre de descentes de N3 n'est pas encore lu.", maxi)


def _ordinal(n):
    return "" if n == 1 else f"{n}e "


def _place(n):
    return {1: "la meilleure", 2: "la 2e meilleure", 3: "la 3e meilleure"}.get(n, f"la {n}e meilleure" if n else "hors classement")


def resume(donnees):
    """Une ligne pour le bilan de la mise à jour (accueil du site, journal)."""
    v = " ; ".join(f"{x['equipe']} : " + (f"monte en D1 si au plus {x['max_n3']} équipes d'Île-de-France descendent de N3"
                                           if x.get("max_n3") is not None else ETATS_COURTS[x["etat"]]) for x in donnees["verdicts"])
    jeu = ", ".join(e["court"] for e in donnees["en_jeu"])
    lg = donnees.get("ligue")
    n3 = ((f" · N3 : {lg['n3_sures']} équipe(s) d'Île-de-France 7e ou 8e" + (f", {lg['n3_en_jeu']} en jeu" if lg["n3_en_jeu"] else "")
           if lg["n3_complet"] else f" · N3 : {lg['n3_poules']} poules sur {POULES_N3} lues") if lg else "")
    return ((v + " · ") if v else "") + (f"R3 du 77 : {len(donnees['sures'])} descente(s) sûre(s), {len(donnees['en_jeu'])} en jeu"
                                         + (f" ({jeu})" if jeu else "")) + n3


ETATS_COURTS = {"monte": "monte en D1", "non": "ne monte pas", "attente": "en attente des résultats de R3",
                "reserve": "monte en D1, sauf ajustement de la ligue (descentes de N3 en PN)"}


def texte(donnees):
    """Compte rendu pour le journal de la mise à jour (et pour le relire sans ouvrir le site)."""
    lignes = [f"=== R3 du 77 et montée en D1 (données du {donnees['genere_le'].replace('T', ' ')})"]
    lignes += [f"  {v['texte']}" for v in donnees["verdicts"]]
    for p in donnees["r3"]:
        for e in p["equipes"]:
            if e["statut"]:
                lignes.append(f"  R3 poule {p['nom']} : {e['court']} {rang_texte(e['rang'])}, {e['points']} pts en {e['joues']} : {STATUTS[e['statut']]}")
                lignes += [f"      {mot} : {phrase}" for mot, phrase in e["conditions"]]
        if p["en_jeu"] and p["restes"]:
            lignes.append("      reste : " + ", ".join(f"{court(r['dom'])} – {court(r['ext'])}" for r in p["restes"]))
    lignes.append("  2es de D2 : " + ", ".join(f"{x['place']}. {x['court']} {x['points']} pts" for x in donnees["deuxiemes"]))
    lg = donnees.get("ligue")
    if lg:
        lignes.append(f"  N3 ({lg['n3_poules']} poules sur {POULES_N3}) : équipes d'Île-de-France 7es ou 8es : {lg['n3_sures']} sûres, "
                      f"{lg['n3_en_jeu']} en jeu")
        for x in lg["idf"]:
            lignes.append(f"    N3 poule {x['poule']} : {x['court']} {rang_texte(x['rang'])}, {x['points']} pts en {x['joues']} : {STATUTS[x['statut']]}")
            lignes += [f"        {mot} : {phrase}" for mot, phrase in x["conditions"]]
        for v in lg.get("n3_a_voir", []):
            lignes.append(f"    N3 poule {v['poule']} en entier (une équipe d'Île-de-France y est en jeu, ou 6e et comptée descendante) :")
            lignes += [f"      {rang_texte(r)} {nom} : {pts} pts en {j} matchs, {pg}-{pp}{' (Île-de-France)' if idf_ else ''}"
                       for r, nom, pts, j, pg, pp, idf_ in v["equipes"]]
            lignes.append("      sans résultat : " + (", ".join(f"{a} – {b} ({(d or '?')[:10]})" for a, b, d in v["restes"]) or "aucune")
                          if v["restes"] is not None else "      sans résultat : trop de rencontres, ou résultats et classement qui ne collent pas")
        lignes.append(f"  R3 ({lg['r3_poules']} poules sur {POULES_R3}{'' if lg['r3_fini'] else ', pas toutes finies'}) : moins bons 6es : "
                      + ", ".join(f"{x['place']}. {x['court']} (poule {x['poule']}) {x['pts_inter']} pts en {x['joues']} q {x['quotient']}"
                                  + ("" if x["poule_finie"] else " [poule pas finie]") for x in lg["sixiemes"][:6]))
        lignes.append("    meilleurs 7es : " + ", ".join(f"{x['place']}. {x['court']} (poule {x['poule']}) {x['pts_inter']} pts q {x['quotient']}"
                                                         for x in lg["septiemes"][:5]))
        for n in (range(lg["n_min"], lg["n_max"] + 1) if lg["n3_complet"] else range(0, 9)):
            sc = lg["scenarios"][n]
            lignes.append(f"    si {n} descente(s) de N3 en PN : {effet(n, sc)} ; descentes du 77 de R3 : {sc['m_min']}"
                          + (f" à {sc['m_max']}" if sc["m_max"] != sc["m_min"] else ""))
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Ajustement de la ligue : descentes de N3 en PN (12/12/2026)
# ---------------------------------------------------------------------------
# Tableau des montées et descentes des « Dispositions communes du championnat régional » (ligue d'Île-de-France) :
# tout part du nombre d'équipes d'Île-de-France qui descendent de N3 en PN ; pour la R3, 0, 1, 2 ou 3 descentes : 4, 3,
# 2 ou 1 des meilleurs 7es maintenus ; 4 : rien ; 5, 6, 7 ou 8 : 1, 2, 3 ou 4 des moins bons 6es descendent aussi.
# Classement entre poules (article 15) : points (plus 3 par équipe manquante dans une poule), puis quotients des
# points-parties, des manches et des points-jeu. Aucune équipe dernière de sa poule n'est maintenue. En N3 (16 poules
# de 8, règlements fédéraux II.403.2), le 7e et le 8e descendent au niveau régional.

def _cle_entre_poules(e, n):
    q = lambda a, b: (a or 0) / b if b else float("inf")
    return ((e.get("points") or 0) + 3 * max(0, 8 - n), q(e.get("pg"), e.get("pp")), q(e.get("sg"), e.get("sp")),
            q(e.get("pm"), e.get("pe")))


def ajustement(poules, nb_sures, nb_en_jeu):
    """Descentes d'Île-de-France de N3 (sûres, en jeu), 6es et 7es de R3 classés entre poules, et pour chaque nombre de
    descentes de N3 (0 à 8) les descentes du 77 de R3 qui en découlent ; None sans poule de N3 ni R3 complète. Sans
    toute la N3, le nombre de descentes de N3 reste inconnu (n_min, n_max : None) ; les 9 cas sont quand même calculés."""
    n3 = [p for p in poules if not p.get("feminin") and p.get("niveau") == NIVEAU_N3]
    r3 = [p for p in poules if not p.get("feminin") and p.get("niveau") == NIVEAU_R3]
    if not n3 and len(r3) < POULES_R3:
        return None
    idf, a_voir = [], []
    for p in n3:
        fins = fins_de_poule(p)
        n = len(p["equipes"])
        zone = n - montees.places(p.get("niveau"), p.get("feminin"), n)[1]     # au-delà : places qui descendent
        douteuse = False
        for e in sorted(p["equipes"], key=lambda e: (e.get("rang") or 99, e["nom"])):
            if str(e.get("club") or "").startswith(LIGUE):
                statut = _statut_r3(e, p, fins)
                idf.append({"nom": e["nom"], "court": court(e["nom"]), "poule": p["nom"], "rang": e.get("rang"),
                            "points": e.get("points"), "joues": e.get("joues"), "statut": statut,
                            "conditions": conditions(e["nom"], p, fins) if statut == "en_jeu" else []})
                # 12/12/2026 : une équipe 6e comptée comme descendante (une équipe derrière a encore à jouer) : à montrer
                douteuse = douteuse or statut == "en_jeu" or (statut == "descend" and (e.get("rang") or 99) <= zone)
        if douteuse:   # classement complet et rencontres sans résultat, pour vérifier
            a_voir.append({"poule": p["nom"], "restes": [[court(r["dom"]), court(r["ext"]), r["date"]] for r in (fins or [[]])[0]]
                           if fins else None,
                           "equipes": [[e.get("rang"), court(e["nom"]), e.get("points"), e.get("joues"), e.get("pg"), e.get("pp"),
                                        str(e.get("club") or "").startswith(LIGUE)]
                                       for e in sorted(p["equipes"], key=lambda e: (e.get("rang") or 99, e["nom"]))]})
    idf.sort(key=lambda x: ({"descend": 0, "en_jeu": 1}.get(x["statut"], 2), int(x["poule"]) if str(x["poule"]).isdigit() else 99))
    n_sures = sum(x["statut"] == "descend" for x in idf)
    n_jeu = sum(x["statut"] == "en_jeu" for x in idf)
    sixiemes, septiemes, r3_fini = [], [], True
    for p in r3:
        n = len(p["equipes"])
        r3_fini = r3_fini and all((e.get("joues") or 0) >= n - 1 for e in p["equipes"])
        for e in p["equipes"]:
            x = {"court": court(e["nom"]), "poule": p["nom"], "points": e.get("points"), "joues": e.get("joues"),
                 "poule_finie": all((y.get("joues") or 0) >= n - 1 for y in p["equipes"]),
                 "pts_inter": (e.get("points") or 0) + 3 * max(0, 8 - n), "quotient": round(_quotient(e), 3) if e.get("pp") else None,
                 "dans_le_77": bool(e.get("dans_le_77")), "cle": _cle_entre_poules(e, n)}
            if e.get("rang") == 6:
                sixiemes.append(x)
            elif e.get("rang") == 7 and n > 7:      # le dernier d'une poule n'est jamais maintenu
                septiemes.append(x)
    sixiemes.sort(key=lambda x: x["cle"])
    septiemes.sort(key=lambda x: x["cle"], reverse=True)
    for liste in (sixiemes, septiemes):
        for i, x in enumerate(liste, 1):
            x["place"] = i
            del x["cle"]
    scenarios = {}
    for n in range(0, 9):
        maintiens, en_plus = max(0, 4 - n), min(4, max(0, n - 4))
        sauvees = [x["court"] for x in septiemes[:maintiens] if x["dans_le_77"]]
        descendent = [x["court"] for x in sixiemes[:en_plus] if x["dans_le_77"]]
        m = nb_sures - len(sauvees) + len(descendent)
        scenarios[n] = {"maintiens": maintiens, "en_plus": en_plus, "sauvees": sauvees, "descendent": descendent,
                        "m_min": m, "m_max": m + nb_en_jeu}
    n3_complet, r3_complet = len(n3) >= POULES_N3, len(r3) >= POULES_R3
    return {"n3_poules": len(n3), "r3_poules": len(r3), "complet": n3_complet and r3_complet, "n3_complet": n3_complet,
            "r3_complet": r3_complet, "r3_fini": r3_fini, "idf": idf, "n3_a_voir": a_voir, "n3_sures": n_sures, "n3_en_jeu": n_jeu,
            "n_min": min(n_sures, 8) if n3_complet else None, "n_max": min(n_sures + n_jeu, 8) if n3_complet else None,
            "sixiemes": sixiemes, "septiemes": septiemes, "scenarios": scenarios}


def effet(n, sc):
    """Ce que fait la ligue en R3 avec n descentes de N3 en PN, en mots."""
    if sc["maintiens"]:
        return (f"les {sc['maintiens']} meilleurs 7es de R3 sont maintenus" if sc["maintiens"] > 1 else "le meilleur 7e de R3 est maintenu") \
            + (f", dont {', '.join(sc['sauvees'])}" if sc["sauvees"] else ", aucun du 77")
    if sc["en_plus"]:
        return (f"les {sc['en_plus']} moins bons 6es de R3 descendent aussi" if sc["en_plus"] > 1 else "le moins bon 6e de R3 descend aussi") \
            + (f", dont {', '.join(sc['descendent'])}" if sc["descendent"] else ", aucun du 77")
    return "rien ne change en R3"


def _verdict_ligue(ligue, seuil):
    """(état, texte) d'un 2e de D2 qui monte avec au plus `seuil` descentes du 77 de R3, ajustement de la ligue compris."""
    possibles = list(range(ligue["n_min"], ligue["n_max"] + 1))
    sc = ligue["scenarios"]
    monte = {n: sc[n]["m_max"] <= seuil for n in possibles}
    reste = {n: sc[n]["m_min"] > seuil for n in possibles}
    a, b = ligue["n_min"], ligue["n_max"]
    combien = f"{a}" if a == b else f"de {a} à {b} ({ligue['n3_sures']} sûres, {ligue['n3_en_jeu']} en jeu)"
    tete = f"équipes d'Île-de-France qui descendent de N3 en PN : {combien}"
    provisoire = "" if ligue["r3_fini"] else " (classement des 6es et 7es de R3 pas encore définitif)"
    if all(monte.values()):
        if a == b:
            m = sc[a]["m_max"]
            return "monte", f"{tete} : {effet(a, sc[a])}{provisoire} ; le 77 a {m} descente{'s' if m > 1 else ''} de R3 : elle monte en D1."
        return "monte", f"{tete} ; dans tous les cas, le 77 n'a pas plus de {seuil} descentes de R3{provisoire} : elle monte en D1."
    if all(reste.values()):
        m = min(sc[n]["m_min"] for n in possibles)
        detail = f" : {effet(a, sc[a])}" if a == b else ""
        # Article 16 de la ligue : une place libérée en R3 (désistement, forfait général) sert d'abord à maintenir une
        # équipe qui descend, dans l'ordre du classement entre poules : le meilleur des 6es descendus en plus d'abord
        en_plus = ligue["sixiemes"][:sc[a]["en_plus"]] if a == b else []
        premier = en_plus[-1] if en_plus else None
        recours = (f" Seule une place libérée en R3 (désistement, forfait général) pourrait changer ça : elle irait d'abord à "
                   f"{premier['court']}." if premier and premier["dans_le_77"] else "")
        return "non", f"{tete}{detail}{provisoire} ; le 77 a au moins {m} descentes de R3 : elle ne monte pas.{recours}"
    bons = [n for n in possibles if monte[n]]
    if bons and bons == list(range(a, max(bons) + 1)):
        condition = f"si au plus {max(bons)} équipes d'Île-de-France descendent de N3"
    elif bons:
        condition = "si le nombre de descentes de N3 est " + ", ".join(map(str, bons))
    else:
        condition = "selon les résultats de R3 encore en jeu"
    return "attente", f"{tete}{provisoire} : elle monte {condition}."


MAX_PAGES = 20         # 2 000 rencontres de 1re journée au plus : au-delà, le filtre n'a pas d'effet (essai écarté)
VOISINES = 48          # dernier recours : identifiants de poule voisins de ceux des poules connues (de chaque côté)


def _pages(client, url, ttl):
    """Rencontres d'une liste paginée, MAX_PAGES pages au plus ; None s'il y en a plus (filtre sans effet)."""
    from . import fftt
    elements, page = [], url
    for _ in range(MAX_PAGES):
        d = fftt.lire(client, page, ttl)
        elements += d.get("hydra:member", [])
        suivante = d.get("hydra:view", {}).get("hydra:next")
        if not suivante:
            return elements
        page = suivante[len("/api"):]
    return None


def _poule_trouvee(r, niveau):
    """La poule d'une rencontre si elle est de cette division messieurs du championnat de France, sinon None."""
    from . import fftt
    division = (r.get("division") or {}).get("name")
    pool = r.get("pool") or {}
    if (not division or not pool.get("id") or fftt.division_courte(division) != niveau or fftt.feminin(r)
            or not fftt.championnat_par_equipes(r)):
        return None
    return {"id": pool["id"], "nom": pool.get("name") or "", "division": fftt.libelle_division(division), "niveau": niveau,
            "feminin": False, "equipes": []}


def poules_de_division(client, niveau, debut, fin, connues=()):
    """Toutes les poules messieurs d'une division (N3, R3) : {id: poule au format de departement.equipes_et_poules (sans
    équipes)}. Rencontres de la 1re journée filtrées par l'organisation de la division ; 12/12/2026 : « L08 » marche pour
    la ligue, mais aucun code deviné pour la fédération : la division d'une poule connue (connues : poules déjà vues,
    celles où joue un club du 77) donne son organisation, son identifiant, son nom ; en dernier recours, les poules aux
    identifiants voisins des poules connues."""
    import json as _json
    from urllib.parse import quote

    from . import fftt
    from .reseau import JOUR, ErreurReseau

    q = fftt._q
    connues = [p for p in connues if p.get("id") and p.get("niveau") == niveau and not p.get("feminin")]
    essais = []
    if connues:
        try:
            rs = fftt.rencontres_poule(client, connues[0]["id"], ttl=7 * JOUR)
        except ErreurReseau:
            rs = []
        div = (rs[0].get("division") if rs else None) or {}
        print(f"  {niveau} : division d'une poule connue : "
              + _json.dumps({k: v for k, v in div.items() if k != "contest"}, ensure_ascii=False)[:400], flush=True)
        org = div.get("organization")
        if isinstance(org, dict) and org.get("identifier"):
            essais.append((f"organisation {org['identifier']}", f"{q('division.organization.identifier')}={quote(str(org['identifier']), safe='')}"))
        if isinstance(org, dict) and org.get("@id"):
            essais.append((f"organisation {org['@id']}", f"{q('division.organization')}={quote(org['@id'], safe='')}"))
        if isinstance(org, str):
            essais.append((f"organisation {org}", f"{q('division.organization')}={quote(org, safe='')}"))
        if div.get("@id"):
            essais.append((f"division {div['@id']}", f"{q('division')}={quote(div['@id'], safe='')}"))
        if div.get("id"):
            essais.append((f"division.id {div['id']}", f"{q('division.id')}={div['id']}"))
        if div.get("name"):
            essais.append(("nom de la division", f"{q('division.name')}={quote(div['name'], safe='')}"))
    essais += [(f"organisation {o}", f"{q('division.organization.identifier')}={o}") for o in ORGANISATIONS[niveau]]
    vus = set()
    for libelle, filtre in essais:
        if filtre in vus:
            continue
        vus.add(filtre)
        url = (f"/sport_matches?{filtre}&{q('day.position')}=1&{q('date[after]')}={debut}&{q('date[before]')}={fin}"
               "&itemsPerPage=100")
        try:
            rs = _pages(client, url, 7 * JOUR)
        except ErreurReseau as e:
            print(f"  {niveau} : {libelle} : illisible ({e})", flush=True)
            continue
        if rs is None:
            print(f"  {niveau} : {libelle} : plus de {MAX_PAGES * 100} rencontres, filtre sans effet : écarté", flush=True)
            continue
        trouvees = {x["id"]: x for x in (_poule_trouvee(r, niveau) for r in rs) if x}
        print(f"  {niveau} : {libelle} : {len(rs)} rencontres de 1re journée, {len(trouvees)} poules", flush=True)
        if trouvees:
            return trouvees
    return _voisines(client, niveau, connues) if connues else {}


def _voisines(client, niveau, connues):
    """Poules de la division parmi les identifiants voisins de ceux des poules connues (elles sont créées ensemble)."""
    from . import fftt
    from .reseau import JOUR, ErreurReseau

    ids = [p["id"] for p in connues]
    trouvees = {p["id"]: {k: p.get(k) for k in ("id", "nom", "division", "niveau", "feminin")} | {"equipes": []} for p in connues}
    lus = 0
    for pid in range(min(ids) - VOISINES, max(ids) + VOISINES + 1):
        if pid in trouvees:
            continue
        try:
            rs = fftt.rencontres_poule(client, pid, ttl=30 * JOUR)
        except ErreurReseau:
            continue
        lus += 1
        x = _poule_trouvee(rs[0], niveau) if rs else None
        if x:
            trouvees[pid] = x
    print(f"  {niveau} : poules voisines des {len(ids)} connues : {lus} identifiants lus, {len(trouvees)} poules", flush=True)
    return trouvees


def lire_ligue(client, numero_club, aujourdhui, toutes, deja):
    """Poules de N3 et de R3 messieurs pas encore lues (toutes les poules de ces divisions, pas seulement celles du 77) :
    [poule au format de departement.lignes_des_poules]. toutes : les poules déjà connues (la division la plus basse) ;
    deja : identifiants des poules déjà lues."""
    from . import departement, fftt

    debut, fin = fftt.bornes_phase(aujourdhui)
    print("Ajustement de la ligue : toutes les poules de N3 et de R3 messieurs", flush=True)
    trouvees = {}
    for niveau in (NIVEAU_N3, NIVEAU_R3):
        trouvees.update(poules_de_division(client, niveau, debut, fin, toutes))
    connues = {p["id"]: p for p in toutes if p.get("id")}
    a_lire = {pid for pid in trouvees if pid not in deja}
    if not a_lire:
        return []
    for pid in a_lire:
        connues.setdefault(pid, trouvees[pid])
    resultats_poules = {}
    devenirs = montees.analyser(client, connues, departement.rang_niveau, aujourdhui, resultats_poules, seulement=a_lire)
    return departement.lignes_des_poules([connues[pid] for pid in a_lire], devenirs, resultats_poules, numero_club, {})


# ---------------------------------------------------------------------------
# Lecture rapide (choix « R3 » de la mise à jour)
# ---------------------------------------------------------------------------

def recuperer(client, numero_club, aujourdhui=None):
    """Relit seulement les poules à suivre (a_suivre) ; clubs et poules du 77 viennent du cache de la page Clubs du 77
    (gardés une semaine)."""
    from . import departement, fftt

    aujourdhui = aujourdhui or date.today()   # None : la mise à jour du jour (12/12/2026 : plantait sans date)
    phase, saison = fftt.phase_et_saison(aujourdhui)
    debut, fin = fftt.bornes_phase(aujourdhui)
    print("1/2 Clubs et poules du 77 (API FFTT, gardés une semaine)", flush=True)
    clubs = departement.clubs_du_departement(client, debut)
    _, poules = departement.equipes_et_poules(client, clubs, debut, fin)
    ids = {pid for pid, p in poules.items() if a_suivre(p, clubs)}
    print(f"2/2 Classements de {len(ids)} poules (R3 avec un club du 77, D2) : rencontres et feuilles de match", flush=True)
    resultats_poules = {}
    devenirs = montees.analyser(client, poules, departement.rang_niveau, aujourdhui, resultats_poules, seulement=ids)
    lignes = departement.lignes_des_poules([p for p in poules.values() if p.get("id") in ids], devenirs, resultats_poules,
                                           numero_club, {num: {"equipes": []} for num in clubs})
    lignes += ligue_sans_bloquer(client, numero_club, aujourdhui, poules.values(), ids)
    return analyser(lignes, nombre_de_poules(poules.values()), saison=saison, phase=phase)


def ligue_sans_bloquer(client, numero_club, aujourdhui, toutes, deja):
    """lire_ligue ; une erreur (API qui change...) laisse le suivi sans l'ajustement de la ligue, avec la réserve."""
    from .reseau import ErreurReseau
    try:
        return lire_ligue(client, numero_club, aujourdhui or date.today(), list(toutes), set(deja))
    except (ErreurReseau, Exception) as e:  # noqa: BLE001
        print(f"::warning::Ajustement de la ligue (N3, R3) non lu : {type(e).__name__} : {e}", flush=True)
        return []


def nombre_de_poules(poules):
    """{niveau: nombre de poules messieurs}."""
    return dict(Counter(p.get("niveau") for p in poules if p.get("id") and not p.get("feminin")))
