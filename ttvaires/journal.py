"""Journal des mises à jour : page /log/ (03/12/2026).

Demandé le 03/12/2026 : « une page /log/ … qui écrit tout ce qui a été mis à jour, ce qui a évolué, ce qu'il y a de
nouveau à chaque fois que je lance une mise à jour, que ce soit une mise à jour tout, publication … par exemple un
des joueurs de mon club a vu son nombre de points évoluer car il a des résultats qui sont remontés dans l'API ».
Seulement ce qui concerne le club de Vaires (pas les adversaires, ni le 77, ni les matchs du lundi des autres).

À chaque mise à jour en ligne (toutes passent par le workflow GitHub, même celles lancées du PC, et la
« Publication seule »), après le chiffrement des pages :
1. l'état du club est relevé dans le site prêt à publier (les pages refaites ou reprises du site en ligne, lues
   avec MOT_DE_PASSE_SITE) : joueurs (points virtuels, parties, points mensuels, classements), effectif, équipes
   (France, Paris, jeunes : rencontres, scores, feuilles, dates, place dans la poule), individuels, et le site
   (documents de l'espace club, espaces à part, archives, affiche Top club, Marathonien du lundi) ;
2. il est comparé à celui de la mise à jour précédente, gardé avec l'historique dans log/journal.chiffre (repris
   du site en ligne, ou du cache des mises à jour) ;
3. une entrée est ajoutée (une ligne « rien de nouveau » si rien n'a changé), avec les nouveautés du site (commits
   depuis la mise à jour précédente) et un bloc technique (type, déclenchement, durée, pages refaites, bilans) ;
4. la page /log/ est écrite : même mot de passe et même clé que /mardi/ (secret MOT_DE_PASSE_LUNDI, clé de
   /lundi/ retenue par le navigateur), aucun lien ni raccourci sur le site ; l'application Android l'ouvre par le
   bouton Logs de l'onglet Lundi. Historique : toute la saison (à partir du 1er juillet).
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import publier, ressources, v2

RACINE = Path(__file__).resolve().parent.parent
CHEMIN = "log"
CLE_DE = "lundi"  # même mot de passe (secret) et même clé que /mardi/ : retenue sur l'une, l'autre s'ouvre directement
SECRET = "MOT_DE_PASSE_LUNDI"
FICHIER = "journal.chiffre"
CACHE = RACINE / "cache" / FICHIER
GABARIT = Path(__file__).with_name("gabarit_journal.html")
VERSION = 1
CLUB = "08770250"
TYPES = {"tout": "Tout", "resultats": "Résultats", "effectif": "Effectif", "virtuel": "Classement virtuel",
         "adversaires": "Adversaires", "indivs": "Individuels", "departement": "Clubs du 77", "r3": "R3 et montée de Vaires 4",
         "publication": "Publication seule"}
DECLENCHEMENTS = {"schedule": "automatique du lundi", "workflow_dispatch": "lancée à la main (téléphone, PC ou GitHub)",
                  "push": "après un envoi de code"}
CHAMPIONNATS = {"france": "France", "paris": "Paris", "jeunes": "Jeunes"}
SECTIONS = ["joueurs", "equipes", "indivs", "effectif", "site"]


def fr(jour):
    """2026-11-28 → 28/11/2026 (et 28/11 avec court)."""
    return "/".join(reversed(jour[:10].split("-"))) if jour else ""


def court(jour):
    return fr(jour)[:5]


def nombre(v):
    """914.75 → « 914,75 », 900.0 → « 900 »."""
    r = round(float(v), 2)
    texte = f"{r:.2f}".rstrip("0").rstrip(".")
    return texte.replace(".", ",") if texte != "-0" else "0"


def signe(v):
    r = round(float(v), 2)
    return ("+" if r > 0 else "−" if r < 0 else "") + nombre(abs(r))


def rang(n):
    """1 → « 1er », 3 → « 3e »."""
    return "?" if n is None else f"{n}er" if n == 1 else f"{n}e"


def saison(jour):
    """Saison sportive d'une date (AAAA-MM-JJ) : 2026-2027 du 1er juillet 2026 au 30 juin 2027."""
    a, m = int(jour[:4]), int(jour[5:7])
    return f"{a}-{a + 1}" if m >= 7 else f"{a - 1}-{a}"


def ligne(texte, details=(), sens=0):
    """Une ligne du journal : texte, sous-lignes, sens (+1 gain, −1 perte, 0 neutre : couleur de la page)."""
    return {"t": texte, "d": list(details), "s": sens}


# ---------------------------------------------------------------- état du club

def _nom(j):
    return f"{j.get('prenom', '')} {j.get('nom', '')}".strip()


def _adversaire(a):
    return (a.get("libelle") or a.get("nom") or "") if isinstance(a, dict) else (a or "")


def joueurs(virtuel, effectif):
    """{licence: {nom, virtuels, classement, classement_virtuel, mensuels, parties: {id: [date, compétition,
    adversaire, points de l'adversaire, victoire, points gagnés]}}} des joueurs de Vaires."""
    res = {}
    for j in (virtuel or {}).get("joueurs") or []:
        res[str(j["id"])] = {
            "nom": _nom(j), "virtuels": j.get("virtuels"), "classement_virtuel": j.get("classement_virtuel"),
            "parties": {str(p["id"]): [p.get("date"), p.get("competition"), p.get("adversaire"), p.get("adv_points"),
                                       bool(p.get("victoire")), p.get("points")] for p in j.get("parties") or []}}
    for j in (effectif or {}).get("joueurs") or []:
        x = res.setdefault(str(j.get("licence") or j.get("id")), {"nom": _nom(j), "parties": {}})
        x.update(classement=j.get("classement"), mensuels=j.get("points_mensuels"))
    return res


def licencies(effectif):
    if not effectif:
        return None
    return {str(j.get("licence") or j.get("id")): {"nom": _nom(j), "categorie": j.get("categorie"), "loisir": bool(j.get("loisir")),
                                                   "points": j.get("points")} for j in effectif.get("joueurs") or []}


def equipes(calendriers, feuilles):
    """{« france:v1 »: {nom, championnat, division, rang, points, nb, rencontres: {journée: {date, heure, adversaire,
    domicile, score, feuille}}}} : calendrier complet et place dans la poule des équipes de Vaires (France : page
    adversaires ; Paris, jeunes : leurs pages), état des feuilles de match (page rencontres)."""
    res = {}
    for champ, donnees in calendriers.items():
        for e in (donnees or {}).get("equipes") or []:
            cle = f"{champ}:{e.get('id')}"
            lignes = e.get("classement") or []
            nous = next((l for l in lignes if l.get("libelle") == e.get("libelle")), None) \
                or next((l for l in lignes if l.get("club") == CLUB), None)
            res[cle] = {"nom": e.get("nom_court") or e.get("libelle"), "libelle": e.get("libelle"), "championnat": champ,
                        "feminine": e.get("championnat") == "F", "division": e.get("division"),
                        "rang": nous.get("rang") if nous else None, "points": nous.get("points") if nous else None,
                        "nb": len(lignes), "rencontres": {}}
            for r in e.get("rencontres") or []:
                res[cle]["rencontres"][str(r.get("journee"))] = {
                    "date": r.get("date_reelle") or r.get("date"), "heure": r.get("heure"), "adversaire": _adversaire(r.get("adversaire")),
                    "domicile": bool(r.get("vaires_domicile")), "score": r.get("score"), "feuille": None}
    for champ, donnees in feuilles.items():  # rencontres jouées : feuille de match saisie ou non
        for r in (donnees or {}).get("rencontres") or []:
            e = _equipe_de(r, [e for e in res.values() if e["championnat"] == champ])
            x = e["rencontres"].get(str(r.get("journee"))) if e else None
            if x is not None:
                x["feuille"] = r.get("etat")
    return res


def _equipe_de(r, candidates):
    """L'équipe d'une rencontre de la page rencontres (« VAIRES 1 F ») : par le nom court (« Vaires 1 F »), sinon par le
    libellé de la poule (« VAIRES CVTT 1 ») chez les équipes du même sexe (l'équipe féminine a souvent le même)."""
    for e in candidates:
        if _meme_equipe(e["nom"], r.get("equipe")):
            return e
    return next((e for e in candidates if e.get("feminine") == bool(r.get("feminine")) and _meme_equipe(e.get("libelle"), r.get("equipe"))), None)


def _meme_equipe(nom_court, equipe):
    """« Vaires 1 » et « VAIRES 1 » (pages différentes, même équipe)."""
    simple = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("cvtt", ""))
    return bool(nom_court) and simple(nom_court) == simple(equipe)


def individuels(indivs):
    """{« compétition|titre|date »: {titre, competition, date, horaire, lieu, joueurs: {licence: nom}, resultats:
    {licence: [rang, v, d]}}} des poules où joue au moins un joueur de Vaires."""
    if not indivs:
        return None
    res = {}
    for p in indivs.get("poules") or []:
        vaires = {str(j.get("licence")): _nom(j) for j in p.get("joueurs") or [] if j.get("vaires")}
        if not vaires:
            continue
        classement = {str(c.get("licence")): [c.get("rang"), c.get("v"), c.get("d")]
                      for c in ((p.get("resultats") or {}).get("classement") or []) if str(c.get("licence")) in vaires}
        res[f"{p.get('competition')}|{p.get('titre')}|{p.get('date')}"] = {
            "titre": p.get("titre"), "competition": p.get("competition"), "date": p.get("date"), "horaire": p.get("horaire"),
            "lieu": p.get("lieu"), "joueurs": vaires, "resultats": classement}
    return res


def _empreinte(fichier):
    return hashlib.sha256(fichier.read_bytes()).hexdigest()[:16] if fichier.exists() else None


def marathonien(dossier, mot_de_passe):
    """Soirées de /mardi/ (Marathonien du lundi) : {soirees, derniere, matchs} ; None sans le secret."""
    fichier = Path(dossier) / "espace-mardi.html.scelle"
    if not mot_de_passe or not fichier.exists():
        return None
    try:
        from .roi_du_lundi import extraire

        d = extraire(ressources.desceller(fichier.read_bytes(), mot_de_passe, CLE_DE).decode("utf-8"))
        jours = sorted(f["date"] for f in d.get("sheets") or [])
        return {"soirees": len(jours), "derniere": jours[-1] if jours else None, "matchs": len(d.get("matches") or [])}
    except Exception:
        return None


def site_du_club(site, dossier, mot_de_passe_lundi=None):
    """Documents de l'espace club, espaces à part (empreinte de la page déposée), archives, affiche Top club,
    dates des pages et bilan de la dernière lecture (etat.json)."""
    liste = ressources.lire(dossier)
    etat = json.loads((Path(site) / "etat.json").read_text(encoding="utf-8")) if (Path(site) / "etat.json").exists() else {}
    documents = {f"{r.get('nom')}|{d.get('fichier') or d.get('titre')}": {"rubrique": r.get("nom"), "titre": d.get("titre")}
                 for r in liste.get("rubriques") or [] for d in r.get("documents") or []}
    espaces = {e["chemin"]: {"titre": e.get("titre"), "empreinte": _empreinte(Path(dossier) / f"{e['fichier']}.scelle")
                             or _empreinte(Path(dossier) / f"{e['fichier']}.chiffre")} for e in liste.get("espaces") or []}
    affiche = next((i.get("date") for n, i in (etat.get("images") or {}).items() if "top_club" in n), None)
    return {"documents": documents, "espaces": espaces, "archives": sorted((etat.get("archives") or {}).keys()),
            "affiche": affiche, "pages": {n: p.get("date") for n, p in (etat.get("pages") or {}).items()},
            "maj": etat.get("derniere_maj") or {}, "marathonien": marathonien(dossier, mot_de_passe_lundi)}


def etat_du_club(site, cle_site, dossier=None, mot_de_passe_lundi=None):
    """État du club dans le site prêt à publier (une source illisible : None, l'état précédent est gardé)."""
    lire = lambda page, champ=None: v2.lire_page(site, page, cle_site, champ)
    virtuel, effectif = lire("classement_virtuel.html"), lire("effectif.html")
    calendriers = {"france": lire("adversaires.html"), "paris": lire("paris.html"), "jeunes": lire("jeunes.html")}
    feuilles = {"france": lire("rencontres.html"), "paris": lire("rencontres.html", "paris"), "jeunes": lire("rencontres.html", "jeunes")}
    return {
        "joueurs": joueurs(virtuel, effectif) if (virtuel or effectif) else None,
        "effectif": licencies(effectif),
        "equipes": equipes(calendriers, feuilles) if any(calendriers.values()) else None,
        "indivs": individuels(lire("indivs.html")),
        "site": site_du_club(site, dossier or ressources.DOSSIER, mot_de_passe_lundi),
    }


# ---------------------------------------------------------------- différences

def _partie(p):
    date, competition, adversaire, adv_points, victoire, points = p
    adv = f"{adversaire} ({nombre(adv_points)})" if adv_points is not None else (adversaire or "?")
    return (f"{court(date)} · {competition or 'compétition'} : {'victoire' if victoire else 'défaite'} contre {adv}"
            + (f" : {signe(points)}" if points is not None else ""))


def diff_joueurs(avant, apres):
    lignes = []
    for lic, j in sorted(apres.items(), key=lambda kv: kv[1]["nom"].lower()):
        a = avant.get(lic)
        if a is None:
            if j.get("virtuels") is not None and avant:
                lignes.append(ligne(f"{j['nom']} : nouveau dans le classement virtuel ({nombre(j['virtuels'])})"))
            continue
        details, sens = [], 0
        nouvelles = sorted((p for i, p in j["parties"].items() if i not in a.get("parties", {})), key=lambda p: p[0] or "")
        retirees = sorted((p for i, p in a.get("parties", {}).items() if i not in j["parties"]), key=lambda p: p[0] or "")
        details += [_partie(p) for p in nouvelles] + [f"partie retirée : {_partie(p)}" for p in retirees]
        va, vb = a.get("virtuels"), j.get("virtuels")
        titre = j["nom"]
        if va is not None and vb is not None and abs(vb - va) >= 0.005:
            titre += f" : {nombre(va)} → {nombre(vb)} ({signe(vb - va)})"
            sens = 1 if vb > va else -1
            if not nouvelles and not retirees:
                details.append("points recalculés (sans nouvelle partie)")
        for cle, libelle in (("mensuels", "points mensuels officiels"), ("classement", "classement officiel"),
                             ("classement_virtuel", "classement virtuel")):
            x, y = a.get(cle), j.get(cle)
            if x is not None and y is not None and x != y:
                details.append(f"{libelle} : {nombre(x)} → {nombre(y)}" + (f" ({signe(y - x)})" if cle == "mensuels" else ""))
        if details or titre != j["nom"]:
            lignes.append(ligne(titre, details, sens))
    return lignes


def diff_effectif(avant, apres):
    lignes = []
    for lic, j in sorted(apres.items(), key=lambda kv: kv[1]["nom"].lower()):
        if lic not in avant:
            infos = ", ".join(x for x in (j.get("categorie"), "loisir" if j.get("loisir") else None,
                                           f"{j['points']} points" if j.get("points") else None) if x)
            lignes.append(ligne(f"Nouveau licencié : {j['nom']}" + (f" ({infos})" if infos else ""), sens=1))
    for lic, j in sorted(avant.items(), key=lambda kv: kv[1]["nom"].lower()):
        if lic not in apres:
            lignes.append(ligne(f"N'est plus dans l'effectif : {j['nom']}", sens=-1))
    return lignes


def _resultat(r):
    """« victoire 23-19 contre X » (score du point de vue de Vaires)."""
    a, b = r["score"]
    nous, eux = (a, b) if r.get("domicile") else (b, a)
    issue = "victoire" if nous > eux else "défaite" if nous < eux else "nul"
    return issue, f"{issue} {nous}-{eux} contre {r.get('adversaire') or '?'}", (1 if nous > eux else -1 if nous < eux else 0)


def _quand(r):
    return f"{court(r.get('date'))}" + (f" {r['heure']}" if r.get("heure") else "")


def diff_equipes(avant, apres):
    lignes = []
    for cle, e in apres.items():
        a = avant.get(cle)
        nom = f"{e['nom']} ({CHAMPIONNATS.get(e['championnat'], e['championnat'])})"
        if a is None:
            if avant:
                lignes.append(ligne(f"{nom} : nouvelle équipe, {len(e['rencontres'])} rencontre(s) au calendrier"))
            continue
        details, sens = [], 0
        nouvelles = [j for j in e["rencontres"] if j not in a["rencontres"]]
        if nouvelles:
            details.append(f"calendrier : {len(nouvelles)} nouvelle(s) rencontre(s) (J{', J'.join(sorted(nouvelles, key=int))})")
        for j, r in sorted(e["rencontres"].items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0):
            x = a["rencontres"].get(j)
            if x is None:
                continue
            if r.get("score") and r["score"] != x.get("score"):
                _, texte, s = _resultat(r)
                feuille = {"complet": "feuille de match saisie", "sans_feuille": "feuille pas encore saisie"}.get(r.get("feuille"))
                notes = [n for n in ("score corrigé" if x.get("score") else None, feuille) if n]
                details.append(f"J{j} ({court(r.get('date'))}) : {texte}" + (f" ({', '.join(notes)})" if notes else ""))
                sens = sens or s
            elif r.get("feuille") == "complet" and x.get("feuille") not in (None, "complet"):
                details.append(f"J{j} : feuille de match saisie")
            elif not r.get("score") and (r.get("date"), r.get("heure")) != (x.get("date"), x.get("heure")):
                details.append(f"J{j} contre {r.get('adversaire') or '?'} : {_quand(x)} → {_quand(r)}")
        if e.get("rang") is not None and a.get("rang") is not None and e["rang"] != a["rang"]:
            details.append(f"poule : {rang(a['rang'])} → {rang(e['rang'])} sur {e['nb']}" + (f" ({e['points']} pts)" if e.get("points") is not None else ""))
            sens = sens or (1 if e["rang"] < a["rang"] else -1)
        if details:
            lignes.append(ligne(nom, details, sens))
    return lignes


def diff_indivs(avant, apres):
    lignes = []
    for cle, p in sorted(apres.items(), key=lambda kv: (kv[1].get("date") or "", kv[0])):
        a = avant.get(cle)
        titre = f"{p.get('competition') or 'Individuels'} · {p.get('titre')} ({fr(p.get('date'))})"
        if a is None:
            if avant is not None:
                lieu = ", ".join(x for x in (p.get("horaire"), p.get("lieu")) if x)
                lignes.append(ligne(f"Poule publiée : {titre}", [", ".join(sorted(p["joueurs"].values()))] + ([lieu] if lieu else [])))
            continue
        nouveaux = {lic: r for lic, r in p["resultats"].items() if r != a.get("resultats", {}).get(lic)}
        if nouveaux:
            lignes.append(ligne(f"Résultats : {titre}", [f"{p['joueurs'].get(lic, lic)} : {rang(r[0])}" + (f" ({r[1]} V – {r[2]} D)" if r[1] is not None else "")
                                                         for lic, r in sorted(nouveaux.items(), key=lambda kv: kv[1][0] or 99)]))
    return lignes


def diff_site(avant, apres, commits=()):
    lignes = []
    if commits:
        lignes.append(ligne("Nouveautés du site", list(commits)))
    for cle, d in apres.get("documents", {}).items():
        if cle not in avant.get("documents", {}):
            lignes.append(ligne(f"Document ajouté à l'espace club : {d.get('titre')} ({d.get('rubrique')})", sens=1))
    marathon = False  # /lundi/ et /mardi/ : le Marathonien du lundi, une seule ligne
    for chemin, e in apres.get("espaces", {}).items():
        x = avant.get("espaces", {}).get(chemin)
        if x is None:
            lignes.append(ligne(f"Nouvel espace : /{chemin}/ ({e.get('titre')})"))
        elif e.get("empreinte") != x.get("empreinte"):
            if chemin in ("lundi", "mardi"):
                marathon = True
            else:
                lignes.append(ligne(f"Page /{chemin}/ mise à jour ({e.get('titre')})"))
    m, n = avant.get("marathonien"), apres.get("marathonien")
    if n and m and n.get("derniere") != m.get("derniere"):
        lignes.append(ligne(f"Le Marathonien du lundi : soirée du {fr(n['derniere'])} ajoutée",
                            [f"{n['soirees']} lundis, {n['matchs']} matchs retenus en tout"], 1))
    elif marathon:
        lignes.append(ligne("Le Marathonien du lundi mis à jour (/lundi/, /mardi/)"))
    for a in apres.get("archives", []):
        if a not in avant.get("archives", []):
            lignes.append(ligne(f"Archive ajoutée : {a}"))
    if apres.get("affiche") and avant.get("affiche") and apres["affiche"] != avant["affiche"]:
        lignes.append(ligne("Affiche Top club refaite"))
    return lignes


def technique(avant, apres, choix, declenchement, duree, lien):
    """Bloc technique : type, déclenchement, durée, pages refaites et bilan de la lecture, lien vers GitHub."""
    t = [f"Type : {TYPES.get(choix, choix or 'Tout')} · {DECLENCHEMENTS.get(declenchement, declenchement or 'à la main')}"]
    if duree:
        t.append(f"Durée : {duree // 60} min {duree % 60:02d} s")
    pages = sorted(n for n, d in apres.get("pages", {}).items() if d and d != avant.get("pages", {}).get(n))
    if pages:
        t.append("Pages refaites : " + ", ".join(n.replace(".html", "").replace(".chiffre", "") for n in pages))
    elif choix == "publication":
        t.append("Rien n'est relu (publication seule) : le site est republié tel quel")
    else:
        t.append("Aucune page refaite (rien de nouveau, ou lecture ratée : voir le journal de GitHub)")
    maj, maj_avant = apres.get("maj") or {}, avant.get("maj") or {}
    if maj.get("fin") and maj.get("fin") != maj_avant.get("fin"):
        t += [f"{b['nom']} : {b['resume']}" for b in maj.get("bilans") or []]
    if lien:
        t.append(f"Journal complet sur GitHub : {lien}")
    return t


def entree(avant, apres, choix="tout", declenchement="", duree=None, lien="", commits=(), maintenant=None):
    """Entrée du journal pour cette mise à jour (avant : l'état précédent, ou None au tout début)."""
    quand = (maintenant or datetime.now()).isoformat(timespec="seconds")
    e = {"id": quand, "date": quand, "type": choix or "tout", "declenchement": declenchement, "sections": {}}
    if avant is None:
        e["sections"]["site"] = [ligne("Début du journal : état du club enregistré", [
            f"{len(apres.get('joueurs') or {})} joueurs suivis, {len(apres.get('equipes') or {})} équipes, "
            f"{len(apres.get('indivs') or {})} poules d'individuels"])]
    else:
        for nom, f in (("joueurs", diff_joueurs), ("equipes", diff_equipes), ("indivs", diff_indivs), ("effectif", diff_effectif)):
            if apres.get(nom) is not None and avant.get(nom) is not None:
                lignes = f(avant[nom], apres[nom])
                if lignes:
                    e["sections"][nom] = lignes
        lignes = diff_site(avant.get("site") or {}, apres.get("site") or {}, commits)
        if lignes:
            e["sections"]["site"] = lignes
    e["rien"] = not e["sections"]
    e["technique"] = technique((avant or {}).get("site") or {}, apres.get("site") or {}, choix, declenchement, duree, lien)
    return e


def fusion(avant, apres):
    """L'état publié : une source illisible cette fois garde sa valeur précédente."""
    if avant is None:
        return apres
    return {k: (apres.get(k) if apres.get(k) is not None else avant.get(k)) for k in set(avant) | set(apres)}


# ---------------------------------------------------------------- historique (chiffré) et page

def _cle(mot_de_passe):
    return publier.cle(mot_de_passe)


def lire_historique(brut, mot_de_passe):
    try:
        return json.loads(publier.dechiffrer(brut, _cle(mot_de_passe)).decode("utf-8"))
    except Exception:
        return None


def historique_precedent(mot_de_passe, en_ligne=None, cache=CACHE):
    """Le journal le plus récent entre celui du site en ligne et celui du cache ; None s'il n'y en a pas."""
    candidats = []
    if cache and Path(cache).exists():
        candidats.append(lire_historique(Path(cache).read_bytes(), mot_de_passe))
    if en_ligne:
        import requests

        try:
            r = requests.get(en_ligne.rstrip("/") + f"/{CHEMIN}/{FICHIER}", params={"t": int(time.time())}, timeout=60)
            if r.ok:
                candidats.append(lire_historique(r.content, mot_de_passe))
        except requests.RequestException as e:
            print(f"  journal en ligne non repris ({e})", flush=True)
    candidats = [c for c in candidats if c and c.get("version") == VERSION]
    return max(candidats, key=lambda c: c.get("date") or "") if candidats else None


def ajouter(historique, e, etat, commit=None):
    """Nouvel historique : l'entrée en tête, les entrées de la saison seulement."""
    s = saison(e["date"])
    entrees = [e] + [x for x in (historique or {}).get("entrees", []) if saison(x["date"]) == s]
    return {"version": VERSION, "date": e["date"], "saison": s, "commit": commit, "etat": etat, "entrees": entrees}


def page(historique):
    """La page /log/ en clair (avant chiffrement) : les entrées, rendues par le navigateur."""
    donnees = json.dumps({"saison": historique["saison"], "entrees": historique["entrees"]}, ensure_ascii=False,
                         separators=(",", ":")).replace("<", "\\u003c")
    return GABARIT.read_text(encoding="utf-8").replace("__JOURNAL__", donnees)


def publier_journal(site, historique, mot_de_passe):
    """Écrit <site>/log/index.html (page de mot de passe de /mardi/) et <site>/log/journal.chiffre (historique)."""
    from .netlify import chiffrer_stable

    dossier = Path(site) / CHEMIN
    dossier.mkdir(parents=True, exist_ok=True)
    cle = _cle(mot_de_passe)
    brut = json.dumps(historique, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (dossier / FICHIER).write_bytes(chiffrer_stable(brut, cle))
    chiffre = chiffrer_stable(page(historique).encode("utf-8"), cle)
    (dossier / "index.html").write_text(publier.page_verrouillee_chiffree(
        chiffre, "Logs des mises à jour", ressources.stockage_a_part(CLE_DE), ressources.CONSIGNE_A_PART), encoding="utf-8")
    return dossier


def commits_depuis(depuis, repertoire=RACINE):
    """Titres des commits du code depuis la mise à jour précédente (pas ceux de la mise à jour elle-même)."""
    if not depuis:
        return []
    try:
        sortie = subprocess.run(["git", "log", f"--since={depuis}", "--no-merges", "--format=%an%x09%s"], cwd=repertoire,
                                capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [titre for auteur, _, titre in (l.partition("\t") for l in sortie.splitlines())
            if titre and "github-actions" not in auteur and not titre.startswith("Mise à jour du site")][:40]


def commit_courant(repertoire=RACINE):
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repertoire, capture_output=True, text=True, timeout=30).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def main(arguments=None):
    p = argparse.ArgumentParser(description="Journal des mises à jour (/log/)")
    p.add_argument("site", type=Path, nargs="?", default=RACINE / "site", help="site prêt à publier")
    p.add_argument("--en-ligne", help="adresse du site en ligne (journal précédent)")
    a = p.parse_args(arguments)
    mot_de_passe_site, mot_de_passe = os.environ.get("MOT_DE_PASSE_SITE", ""), os.environ.get(SECRET, "")
    if not mot_de_passe or not mot_de_passe_site:
        print(f"::warning::Journal (/log/) non fait : secret {SECRET} ou MOT_DE_PASSE_SITE absent.")
        return 0
    precedent = historique_precedent(mot_de_passe, a.en_ligne)
    avant = (precedent or {}).get("etat")
    apres = fusion(avant, etat_du_club(a.site, publier.cle(mot_de_passe_site), mot_de_passe_lundi=mot_de_passe))
    debut = os.environ.get("DEBUT_MAJ")
    duree = int(time.time()) - int(debut) if debut and debut.isdigit() else None
    lien = ""
    if os.environ.get("GITHUB_RUN_ID") and os.environ.get("GITHUB_REPOSITORY"):
        lien = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    e = entree(avant, apres, os.environ.get("CHOIX", "tout"), os.environ.get("GITHUB_EVENT_NAME", ""), duree, lien,
               commits_depuis((precedent or {}).get("date")))
    historique = ajouter(precedent, e, apres, commit_courant())
    publier_journal(a.site, historique, mot_de_passe)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes((a.site / CHEMIN / FICHIER).read_bytes())
    n = sum(len(x) for x in e["sections"].values())
    print(f"Journal (/log/) : {'rien de nouveau' if e['rien'] else f'{n} ligne(s)'} ; {len(historique['entrees'])} mise(s) à jour cette saison",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
