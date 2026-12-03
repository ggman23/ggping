"""Règles de brûlage FFTT (championnat par équipes) et analyse des rencontres.

Règles appliquées (validées, cf. CAHIER_DES_CHARGES.md) :

1. Brûlage : un joueur peut jouer en équipe N tant qu'il a disputé moins de 2 rencontres,
   dans la phase, dans des équipes de numéro < N (plus fortes).
2. Un seul match par journée (la J1 régionale du samedi et la J1 départementale du
   vendredi sont la même journée).
3. Règle de la J2 : à la 2e journée, une équipe ne peut aligner qu'un seul joueur ayant
   joué la J1 dans une équipe de numéro < N.

Le championnat masculin ("M") et le championnat féminin ("F") sont indépendants.
"""

from collections import defaultdict
from datetime import date

from .placements import placements

TAILLE_EQUIPE_DEFAUT = 4


def participations(club, championnat):
    """Matchs joués par chaque joueur du club : {id_joueur: [participation, ...]}.

    Une participation vaut {"journee", "date", "numero", "libelle"}, triées dans l'ordre
    chronologique.
    """
    res = defaultdict(list)
    for equipe in club.get("equipes", []):
        if equipe.get("championnat") != championnat or equipe.get("numero") is None:
            continue
        for compo in equipe.get("compositions", []):
            for id_joueur in compo.get("joueurs", []):
                res[id_joueur].append({
                    "journee": compo.get("journee"),
                    "date": compo.get("date"),
                    "numero": equipe["numero"],
                    "libelle": equipe.get("libelle"),
                })
    for parts in res.values():
        parts.sort(key=lambda p: (p.get("date") or "", p.get("journee") or 0))
    return dict(res)


# Matchs dans des équipes plus fortes à partir desquels un joueur est brûlé : championnat de France 2 (FFTT) ;
# championnat de Paris 3 (règlement de la ligue IDF, article 12 : « ayant joué 3 fois ou plus dans une équipe de
# numéro inférieur » ; un tel joueur peut encore jouer, mais un seul par groupe de 3 d'une équipe 2, 3...)
SEUILS = {"france": 2, "paris": 3}


def equipe_max(parts, seuil=2):
    """Numéro de la plus faible équipe où le joueur peut encore jouer (None = aucune limite).

    Le joueur peut jouer en équipe N tant qu'il a moins de `seuil` matchs dans des équipes de
    numéro < N : la limite est donc le seuil-ième plus petit numéro d'équipe dans lequel il a joué.
    """
    numeros = sorted(p["numero"] for p in parts)
    return numeros[seuil - 1] if len(numeros) >= seuil else None


def brulage_par_equipe(parts, numeros, seuil=2):
    """Pour chaque numéro d'équipe : le joueur est-il brûlé, et à cause de quels matchs ?

    `parts` : matchs du joueur dans un même championnat (chacun avec "numero"). Brûlé pour
    l'équipe N = au moins `seuil` matchs dans des équipes de numéro < N. Renvoie
    {N: {"brule": bool, "plus_fortes": [numéros des équipes plus fortes où il a joué]}}.
    """
    res = {}
    for n in numeros:
        plus_fortes = sorted(p["numero"] for p in parts if p["numero"] < n)
        res[n] = {"brule": len(plus_fortes) >= seuil, "plus_fortes": plus_fortes}
    return res


def _avant(part, journee, date_match):
    """La participation a-t-elle eu lieu avant la rencontre analysée ?"""
    if date_match and part.get("date"):
        return part["date"] < date_match
    return (part.get("journee") or 0) < journee


def _meme_journee(part, journee, date_match):
    """Participation à la même journée, jouée juste avant (ex. samedi régional -> vendredi)."""
    if part.get("journee") != journee:
        return False
    if date_match and part.get("date"):
        ecart = date.fromisoformat(date_match) - date.fromisoformat(part["date"])
        return 0 < ecart.days < 7
    return False


def points_tri(joueur):
    """Points utilisés pour classer les joueurs : mensuels si connus, sinon officiels."""
    return joueur.get("points_mensuels") or joueur.get("points") or 0


def taille_equipe(club, championnat, numero):
    """Nombre de joueurs par rencontre, déduit des compositions déjà connues."""
    for equipe in club.get("equipes", []):
        if equipe.get("championnat") == championnat and equipe.get("numero") == numero:
            tailles = [len(c.get("joueurs", [])) for c in equipe.get("compositions", [])]
            if any(tailles):
                return max(tailles)
    return TAILLE_EQUIPE_DEFAUT


def analyse_rencontre(club, championnat, numero, journee, date_match=None, seuil=2):
    """Qui peut jouer dans l'équipe `numero` du club pour la journée `journee` ?

    Ne tient compte que des matchs joués avant la rencontre. Renvoie des listes d'identifiants
    de joueurs (triées par points décroissants) :

    - probable    : composition probable (estimation) ;
    - habitues    : joueurs ayant déjà joué dans cette équipe ;
    - renforts    : joueurs non brûlés qui ont joué dans une équipe plus forte, hors composition
                    probable (même s'ils ont aussi joué dans cette équipe : « dans_equipe » matchs) ;
    - autres_habitues : joueurs déjà alignés dans cette équipe, hors composition probable et
                    hors renforts (identifiants) ;
    - remplacants : joueurs d'équipes plus faibles ;
    - montees     : ceux d'entre eux hors composition probable (peuvent monter), par points ;
    - non_alignes : joueurs qui n'ont encore joué dans aucune équipe cette phase ;
    - brules      : joueurs qui ne peuvent pas jouer, avec la raison.
    """
    parts = participations(club, championnat)
    joueurs = [
        j for j in club.get("joueurs", [])
        if j.get("renouvele", True) and (championnat != "F" or j.get("sexe") in (None, "F"))
    ]
    joueurs.sort(key=points_tri, reverse=True)

    habitues, renforts, remplacants, non_alignes, brules = [], [], [], [], []
    for joueur in joueurs:
        jid = joueur["id"]
        avant = [p for p in parts.get(jid, []) if _avant(p, journee, date_match)]
        plus_fortes = [p for p in avant if p["numero"] < numero]
        deja = [p for p in avant if _meme_journee(p, journee, date_match)]
        if len(plus_fortes) >= seuil:  # France : 2 ; Paris : 3 (SEUILS)
            equipes = [p["numero"] for p in plus_fortes]
            brules.append({"id": jid, "equipes": equipes,
                           "raison": f"{seuil} matchs en équipes plus fortes ({', '.join(map(str, equipes))})"})
        elif deja:
            brules.append({"id": jid, "equipes": [deja[0]["numero"]],
                           "raison": f"a déjà joué la J{journee} en équipe {deja[0]['numero']}"})
        elif plus_fortes or any(p["numero"] == numero for p in avant):
            nb = sum(p["numero"] == numero for p in avant)
            if nb:
                habitues.append({"id": jid, "nb": nb})
            if plus_fortes:  # renfort possible (retiré plus bas s'il est dans la composition probable)
                renforts.append({
                    "id": jid,
                    "equipes": sorted({p["numero"] for p in plus_fortes}),
                    "j1_plus_forte": journee == 2 and any(p.get("journee") == 1 for p in plus_fortes),
                    "dans_equipe": nb,
                })
        elif avant:
            remplacants.append({"id": jid, "equipes": sorted({p["numero"] for p in avant})})
        else:
            non_alignes.append(jid)

    taille = taille_equipe(club, championnat, numero)
    # Estimation : les habitués d'abord (les plus présents), complétés par les joueurs des
    # équipes juste en dessous, puis par ceux qui n'ont pas encore joué.
    probable = [h["id"] for h in sorted(habitues, key=lambda h: -h["nb"])][:taille]
    for r in sorted(remplacants, key=lambda r: min(r["equipes"])):
        if len(probable) >= taille:
            break
        probable.append(r["id"])
    for jid in non_alignes:
        if len(probable) >= taille:
            break
        probable.append(jid)
    # Un habitué qui a aussi joué en équipe plus forte (ex. J1 en 9 puis J2 en 3) reste un renfort
    # possible s'il n'est pas dans la composition probable : sinon il n'apparaîtrait nulle part.
    renforts = [r for r in renforts if r["id"] not in probable]
    en_renfort = {r["id"] for r in renforts}
    autres_habitues = [h["id"] for h in habitues if h["id"] not in probable and h["id"] not in en_renfort]
    montees = [r for r in remplacants if r["id"] not in probable]

    return {
        "championnat": championnat,
        "numero": numero,
        "journee": journee,
        "date": date_match,
        "taille": taille,
        "probable": probable,
        "habitues": habitues,
        "renforts": renforts,
        "autres_habitues": autres_habitues,
        "remplacants": remplacants,
        "montees": montees,
        "non_alignes": non_alignes,
        "brules": brules,
        "regle_j2": journee == 2 and any(r["j1_plus_forte"] for r in renforts) and seuil == 2,
        "seuil": seuil,
    }


def analyser_championnat(donnees, seuil, aujourdhui=None):
    """Paris et jeunes (03/12/2026) : comme enrichir pour le championnat de France, avec les équipes et compositions des
    clubs adverses dans ce championnat (club["equipes_champ"], adversaires.clubs_des_poules) : analyse de chaque rencontre
    de Vaires à venir, et des autres rencontres de la poule à venir (prochaine de chaque équipe). Paris : brûlé à 3
    matchs en équipes plus fortes (règlement de la ligue, article 12), mais un brûlé par groupe de 3 peut encore jouer."""
    from .adversaires import autres_a_venir
    from .fftt import numero_equipe

    auj = (aujourdhui or date.today()).isoformat()
    clubs = donnees.get("clubs", {})

    def analyse(t, journee, jour):
        club = clubs.get((t or {}).get("club"))
        if not club or not club.get("equipes_champ"):
            return None
        numero = t.get("numero") or numero_equipe(t.get("libelle") or "")
        if numero is None:
            return None
        return analyse_rencontre({"joueurs": club.get("joueurs", []), "equipes": club["equipes_champ"]}, "M", numero, journee, jour, seuil)

    for e in donnees.get("equipes", []):
        for r in e.get("rencontres", []):
            jour = r.get("date_reelle") or r.get("date")
            if r.get("adversaire") and not r.get("score") and jour and jour >= auj:
                a = analyse(r["adversaire"], r["journee"], jour)
                if a:
                    r["analyse"] = a
        autres = autres_a_venir([x for x in e.get("autres", []) if x.get("date") and x["date"] >= auj])
        for x in autres:
            for cote in ("domicile", "exterieur"):
                a = analyse(x[cote], x["journee"], x["date"])
                if a:
                    x[cote]["numero"] = a["numero"]
                    x[cote]["analyse"] = a
        e["autres"] = autres
    return donnees


def _equipe_adverse(club, libelle, championnat):
    for equipe in club.get("equipes", []):
        if equipe.get("championnat") == championnat and equipe.get("libelle") == libelle:
            return equipe
    return None


def enrichir(donnees):
    """Ajoute aux données les parcours des joueurs et l'analyse de chaque rencontre de Vaires."""
    for club in donnees.get("clubs", {}).values():
        parcours = {}
        for championnat in ("M", "F"):
            for jid, parts in participations(club, championnat).items():
                parcours.setdefault(jid, {})[championnat] = {
                    "matchs": [{"j": p["journee"], "n": p["numero"], "d": p["date"]} for p in parts],
                    "equipe_max": equipe_max(parts),
                }
        club["parcours"] = parcours

    for equipe in donnees.get("equipes", []):
        championnat = equipe.get("championnat", "M")
        for renc in equipe.get("rencontres", []):
            adv = renc.get("adversaire")
            if not adv or adv.get("club") not in donnees.get("clubs", {}):
                continue
            club = donnees["clubs"][adv["club"]]
            equipe_adv = _equipe_adverse(club, adv.get("libelle"), championnat)
            numero = adv.get("numero") or (equipe_adv or {}).get("numero")
            if numero is None:
                continue
            adv["numero"] = numero
            date_match = renc.get("date_reelle") or renc.get("date")
            renc["analyse"] = analyse_rencontre(club, championnat, numero, renc["journee"], date_match)
            if equipe_adv:
                alignee = [c for c in equipe_adv.get("compositions", []) if c.get("journee") == renc["journee"]]
                renc["composition_adverse"] = alignee[0]["joueurs"] if alignee else None
                renc["lettres_adverses"] = (alignee[0].get("lettres") or None) if alignee else None
                renc["placements"] = placements(equipe_adv, renc["journee"], date_match)
        # Autres rencontres de la poule (03/12/2026) : qui peut jouer pour chacune des deux équipes
        for autre in equipe.get("autres", []):
            for cote in ("domicile", "exterieur"):
                t = autre[cote]
                club = donnees.get("clubs", {}).get(t.get("club"))
                if not club:  # club non suivi (une autre équipe de Vaires dans la poule, par exemple)
                    continue
                numero = t.get("numero") or (_equipe_adverse(club, t.get("libelle"), championnat) or {}).get("numero")
                if numero is None:
                    continue
                t["numero"] = numero
                t["analyse"] = analyse_rencontre(club, championnat, numero, autre["journee"], autre["date"])
    return donnees
