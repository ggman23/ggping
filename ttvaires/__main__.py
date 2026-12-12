"""Point d'entrée : python -m ttvaires [--adversaires] [--resultats] [--rencontres] [--effectif] [--virtuel] [--demo] [--hors-ligne] [--pas-de-navigateur]."""

import argparse
import json
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from .brulage import SEUILS, enrichir
from .demo import donnees_demo
from .adversaires import donnees_classements, equipes_du_championnat, recuperer
from .effectif import recuperer_effectif
from .progression import donnees_progression
from .rendu import (GABARIT_77, GABARIT_CLASSEMENTS, GABARIT_DOUBLES, GABARIT_EFFECTIF, GABARIT_FICHES, GABARIT_INDIVS, GABARIT_PROGRESSION, GABARIT_RENCONTRES,
                    GABARIT_RESULTATS, GABARIT_VIRTUEL, generer_html)
from .reseau import Client, ErreurReseau
from .resultats import donnees_page, ecrire_xlsx, recuperer_parties, recuperer_rencontres
from .virtuel import recuperer_virtuel
from . import compte_fftt, departement, doubles, fiches, fftt, indivs, suivi_r3, synchro, verifications

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "sortie"
CACHE = RACINE / "cache"
IMPORT = RACINE / "import"  # listes de licenciés enregistrées depuis un navigateur
CLUB_VAIRES = "08770250"


IMAGES = SORTIE / "images"  # images PNG des tableaux, à partager depuis un téléphone
_titres_images = {}


class Contexte:
    """Où écrire les pages, et à quelle date se placer. Pour une archive, la date est celle de la
    veille de la journée suivante : les pages sont refaites telles qu'elles étaient ce jour-là."""

    def __init__(self, sortie=SORTIE, aujourdhui=None):
        self.sortie, self.aujourdhui = Path(sortie), aujourdhui
        self.virtuels = None  # {licence: points virtuels} du classement virtuel (fait avant les résultats)
        self.images = self.sortie / "images"
        self.archive = aujourdhui is not None

    def donnees(self, donnees):
        if self.archive:  # les pages d'une archive se placent à cette date (et non au jour où on les regarde)
            donnees["date_reference"] = self.aujourdhui.isoformat()
        return donnees


def faire_images(nom_fonction, *args, dossier=IMAGES, **options):
    """Images PNG d'une page. Un problème de dessin ne doit jamais empêcher les pages : il est signalé."""
    try:
        from . import images
        resultat = getattr(images, nom_fonction)(*args, dossier, **options)
    except ImportError:
        print("  ! images non générées : bibliothèque Pillow absente (relancer lancer.bat pour l'installer)")
        return []
    except Exception as e:  # noqa: BLE001
        print(f"  ! images non générées : {e}")
        return []
    for chemin, titre in resultat:
        _titres_images[str(chemin)] = titre
    print(f"Images : {len(resultat)} dans {dossier}")
    return [chemin for chemin, _ in resultat]


def page_adversaires(client, club, ctx, tous_les_historiques=False):
    print("=== Adversaires : API FFTT + compléments pingpocket.fr (le premier lancement peut être long :")
    print("pingpocket sature vite ; les suivants sont beaucoup plus rapides grâce au cache).", flush=True)
    # Nouveaux inscrits des clubs adverses : état mémorisé comme celui de la page effectif (pas pour une archive)
    donnees = recuperer(client, club, aujourdhui=ctx.aujourdhui, dossier_import=IMPORT,
                        tous_les_historiques=tous_les_historiques,
                        fichier_etat=None if ctx.archive else CACHE / "effectif_adversaires.json")
    enrichir(donnees)
    nouvelles_competitions = {}
    if not ctx.archive:  # championnat de Paris : ses rencontres sont-elles dans l'API ? (journal et bilan)
        try:
            from . import paris
            competitions = paris.diagnostic_api(client, club, ctx.aujourdhui or datetime.now().date())
            # Compétition par équipes que l'outil ne lit pas encore (France, Paris et jeunes sont branchés : fftt.CHAMPIONNATS)
            from . import fftt
            nouvelles_competitions = {nom: n for nom, n in competitions.items()
                                      if not any(c.lower() in nom.lower() for c in fftt.CHAMPIONNATS.values())}
        except Exception as e:  # noqa: BLE001 (un contrôle ne bloque jamais la mise à jour)
            print(f"  championnat de Paris : contrôle impossible ({type(e).__name__})", flush=True)
    ctx.donnees(donnees)
    (ctx.sortie / "donnees.json").write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
    resume = verifications.afficher_adversaires(donnees["verification"]["journees"], donnees["verification"]["clubs"])
    restants = donnees["sources"].get("historiques_restants")
    if restants:
        resume += f" ; {restants} meilleurs classements pas encore lus (option 8 pour tout lire)"
    if nouvelles_competitions:  # le jour où la ligue ou le comité les saisit : résultats et compositions récupérables
        resume += " ; nouveau dans l'API FFTT : " + ", ".join(f"{nom} ({n} rencontres de Vaires)" for nom, n in nouvelles_competitions.items())
    html = generer_html(donnees, ctx.sortie / "vaires.html")
    # Classements des poules de toutes les équipes du club : une page et une image à partager ; championnat de
    # Paris (sélecteur de la page, image à part) : ses poules lues dans l'API comme celles du championnat de France
    autres_equipes, notes = autres_championnats("classements", lambda ch: (lambda r: {
        "club": donnees["club"], "saison": donnees["saison"], "phase": donnees["phase"], "genere_le": donnees.get("genere_le"),
        "championnat": ch, "equipes": r["equipes"], "detail": r["detail"], "rencontres_poules": r["rencontres_poules"]}
        if r["equipes"] else None)(
        equipes_du_championnat(client, club, ctx.aujourdhui, championnat=ch)), ctx)
    classements = generer_html(donnees_classements(donnees), ctx.sortie / "classements_vaires.html", GABARIT_CLASSEMENTS,
                               autres={ch: donnees_classements(d) for ch, d in autres_equipes.items()})
    fichiers = [html, classements, *faire_images("image_classements", donnees, IMPORT, dossier=ctx.images),
                *[i for ch, d in autres_equipes.items() for i in faire_images("image_classements", d, IMPORT, dossier=ctx.images,
                                                                                prefixe=f"{ch}_")],
                *faire_images("images_adversaires", donnees, dossier=ctx.images, aujourdhui=ctx.aujourdhui)]
    if not ctx.archive:  # championnat de Paris : clubs adverses, leurs joueurs et leur forme (page /paris/)
        try:
            fichiers += page_paris(client, club, ctx, tous_les_historiques, autres_equipes.get("paris"))
        except Exception as e:  # noqa: BLE001 (la page du championnat de France ne dépend pas de celle de Paris)
            print(f"  ! championnat de Paris : page non faite ({type(e).__name__} : {e})", flush=True)
        try:  # championnat des jeunes : les jeunes des clubs adverses (page /jeunes/)
            fichiers.append(page_jeunes(client, club, ctx, tous_les_historiques, (autres_equipes.get("jeunes") or {}).get("equipes")))
        except Exception as e:  # noqa: BLE001
            print(f"  ! championnat des jeunes : page non faite ({type(e).__name__} : {e})", flush=True)
        # Programme de toutes les équipes (France, Paris, jeunes) en une image au format téléphone
        fichiers += faire_images("image_programme", donnees, dossier=ctx.images, aujourdhui=ctx.aujourdhui)
        fichiers += faire_images("image_paris", dossier=ctx.images, aujourdhui=ctx.aujourdhui)  # infographie de Paris
    return fichiers, resume


def page_paris(client, club, ctx, tous_les_historiques=False, api=None):
    """Page /paris/ (et ses images : prochain adversaire de chaque équipe) ; `api` : équipes de Paris lues dans l'API
    (scores, classements, feuilles de la poule : equipes_du_championnat)."""
    from . import paris
    from .adversaires import recuperer_paris

    donnees = recuperer_paris(client, club, aujourdhui=ctx.aujourdhui, dossier_import=IMPORT,
                              tous_les_historiques=tous_les_historiques, fichier_etat=CACHE / "effectif_adversaires_paris.json")
    page = ctx.sortie / "paris_vaires.html"
    page.write_bytes(paris.page(donnees, paris.joueurs_memorises(CACHE / "joueurs_vaires.json"), (api or {}).get("equipes")))
    joueurs = sum(len(c["joueurs"]) for c in donnees["clubs"].values())
    complets = sum(1 for c in donnees["clubs"].values() if c.get("effectif_complet"))
    print(f"Championnat de Paris : {len(donnees['clubs'])} clubs adverses, {joueurs} joueurs, "
          f"{complets} effectifs complets (pingpocket.fr)", flush=True)
    return [page, *faire_images("images_adversaires_paris", donnees, api, dossier=ctx.images, aujourdhui=ctx.aujourdhui)]


def page_jeunes(client, club, ctx, tous_les_historiques=False, resultats=None):
    from . import jeunes
    from .adversaires import recuperer_jeunes

    donnees = recuperer_jeunes(client, club, aujourdhui=ctx.aujourdhui, dossier_import=IMPORT,
                               tous_les_historiques=tous_les_historiques, fichier_etat=CACHE / "effectif_adversaires_jeunes.json")
    page = ctx.sortie / "jeunes_vaires.html"
    page.write_bytes(jeunes.page(donnees, resultats))
    joueurs = sum(len(c["joueurs"]) for c in donnees["clubs"].values())
    loisirs = sum(1 for c in donnees["clubs"].values() for j in c["joueurs"] if j.get("loisir"))
    complets = sum(1 for c in donnees["clubs"].values() if c.get("effectif_complet"))
    print(f"Championnat des jeunes : {len(donnees['clubs'])} clubs adverses, {joueurs} jeunes dont {loisirs} licences loisir, "
          f"{complets} effectifs complets (pingpocket.fr)", flush=True)
    return page


AUTRES_CHAMPIONNATS = ("paris", "jeunes")  # championnats par équipes lus en plus du championnat de France (sélecteur des pages)


def autres_championnats(nom, lire, ctx):
    """{championnat: données} des autres championnats (Paris...) pour une page : une erreur ne bloque jamais la
    page du championnat de France (elle est écrite dans le journal et dans le bilan)."""
    res, notes = {}, []
    for ch in AUTRES_CHAMPIONNATS:
        try:
            d = lire(ch)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {nom} du championnat {ch} non faits ({type(e).__name__} : {e})", flush=True)
            notes.append(f"{ch} : non fait ({type(e).__name__})")
            continue
        if d:
            res[ch] = ctx.donnees(d)
    return res, notes


def page_resultats(client, club, ctx):
    print("=== Résultats des joueurs de Vaires", flush=True)
    resultats = recuperer_parties(client, club, ctx.aujourdhui)
    virtuels = getattr(ctx, "virtuels", None)
    donnees = ctx.donnees(donnees_page(resultats, virtuels))
    autres, notes = autres_championnats("résultats", lambda ch: (lambda r: donnees_page(r, virtuels) if r["parties"] else None)(
        recuperer_parties(client, club, ctx.aujourdhui, championnat=ch)), ctx)
    html = generer_html(donnees, ctx.sortie / "resultats_vaires.html", GABARIT_RESULTATS, autres=autres)
    xlsx = ecrire_xlsx(resultats, ctx.sortie / "resultats_vaires.xlsx")
    print(f"Classeur Excel : {xlsx}")
    pngs = faire_images("images_resultats", donnees, dossier=ctx.images)
    for ch, d in autres.items():
        pngs += faire_images("images_resultats", d, dossier=ctx.images, prefixe=f"{ch}_")
    resume = verifications.afficher_club(resultats["verification"], "résultats des équipes de Vaires")
    resume += "".join(f" ; {ch} : {len(d['lignes'])} lignes (J{', J'.join(str(j['numero']) for j in d['journees'])})"
                      for ch, d in autres.items()) + "".join(f" ; {n}" for n in notes)
    return [html, xlsx, *pngs], resume


def page_rencontres(client, club, ctx):
    print("=== Feuilles de match des équipes de Vaires : parties et scores des manches", flush=True)
    donnees = ctx.donnees(recuperer_rencontres(client, club, ctx.aujourdhui))
    resume = verifications.afficher_club(donnees["verification"], "feuilles de match des équipes de Vaires")
    autres, notes = autres_championnats("feuilles de match", lambda ch: (lambda r: r if r["rencontres"] else None)(
        recuperer_rencontres(client, club, ctx.aujourdhui, championnat=ch)), ctx)
    html = generer_html(donnees, ctx.sortie / "rencontres_vaires.html", GABARIT_RENCONTRES, autres=autres)
    images = [*faire_images("image_recap", donnees, IMPORT, dossier=ctx.images),
              *faire_images("images_rencontres", donnees, dossier=ctx.images)]
    jeunes_dans_paris = False  # 28/11 : les équipes jeunes vont dans le récapitulatif de Paris (s'il y en a un)
    for ch, d in autres.items():
        if not (ch == "jeunes" and jeunes_dans_paris):
            recap_ch = faire_images("image_recap", d, IMPORT, dossier=ctx.images, prefixe=f"{ch}_",
                                    **({"jeunes": autres.get("jeunes")} if ch == "paris" else {}))
            jeunes_dans_paris = ch == "paris" and bool(recap_ch) and bool((autres.get("jeunes") or {}).get("journees"))
            images += recap_ch
        images += faire_images("images_rencontres", d, dossier=ctx.images, prefixe=f"{ch}_")
        avec = [r for r in d["rencontres"] if r.get("parties")]
        resume += f" ; {ch} : {len(avec)} feuille(s) sur {len(d['rencontres'])} rencontre(s) jouée(s)"
    pages = [html, *images]
    if not ctx.archive:  # Doubles (12/12/2026) : toute la saison, championnat de France (hommes, dames) et des jeunes
        try:
            pages += page_doubles(client, club, ctx, donnees, autres.get("jeunes"), autres.get("paris"))
        except Exception as e:  # noqa: BLE001 (jamais bloquant pour les feuilles de match)
            print(f"::warning::Doubles : page non faite ({type(e).__name__} : {e})", flush=True)
    return pages, resume + "".join(f" ; {n}" for n in notes)


def page_doubles(client, club, ctx, france, jeunes, paris=None):
    """Page « Doubles et points pour le club » et ses images : les parties des feuilles de match de la saison (France,
    Paris, jeunes). En phase 2, les feuilles de la phase 1 du championnat de France sont relues (gardées en cache)."""
    from datetime import date
    aujourdhui = ctx.aujourdhui or date.today()
    phase, saison = fftt.phase_et_saison(aujourdhui)
    sources = [("france", france)]
    if phase == 2:
        sources.insert(0, ("france", recuperer_rencontres(client, club, date(int(saison[:4]), 12, 31))))
    if paris:  # 12/12/2026 : « additionne championnat de France et de Paris » (points pour le club)
        sources.append(("paris", paris))
    if jeunes:
        sources.append(("jeunes", jeunes))
    d = doubles.donnees_doubles(sources, aujourdhui)
    print(f"Doubles : {doubles.resume(d)}", flush=True)
    return [generer_html(d, ctx.sortie / "doubles_vaires.html", GABARIT_DOUBLES),
            *faire_images("images_doubles", d, dossier=ctx.images)]


def page_effectif(client, club, ctx):
    print("=== Effectif de Vaires : équipes jouées et brûlages", flush=True)
    # Une archive ne touche pas à l'état des « nouveaux » joueurs (celui du lancement du jour)
    etat = None if ctx.archive else CACHE / f"effectif_{club}.json"
    donnees = ctx.donnees(recuperer_effectif(client, club, aujourdhui=ctx.aujourdhui, fichier_etat=etat, dossier_import=IMPORT))
    resume = verifications.afficher_club(donnees["verification"], "feuilles de match des équipes de Vaires")
    if not donnees["source"]["liste"]:
        resume += " ; liste des licenciés indisponible (voir import/LISEZ-MOI.txt)"
    # Championnat de Paris : même page (sélecteur en haut) avec ses brûlages (3 matchs, un brûlé par groupe de 3)
    autres, notes = autres_championnats("effectif", lambda ch: (lambda d: d if d["equipes"] else None)(
        recuperer_effectif(client, club, aujourdhui=ctx.aujourdhui, dossier_import=IMPORT, championnat=ch))
        if ch in SEUILS else None, ctx)
    html = generer_html(donnees, ctx.sortie / "effectif_vaires.html", GABARIT_EFFECTIF, autres=autres)
    images = faire_images("images_effectif", donnees, dossier=ctx.images)
    for ch, d in autres.items():
        images += faire_images("images_effectif", d, dossier=ctx.images, prefixe=f"{ch}_")
        brules = sum(1 for j in d["joueurs"] if any((b or {}).get("brule") for b in (j.get("brulage") or {}).values()))
        resume += f" ; {ch} : {len(d['equipes'])} équipes, {brules} joueur(s) brûlé(s) pour une équipe"
    return [html, *images], resume + "".join(f" ; {n}" for n in notes)


def page_virtuel(client, club, ctx):
    print("=== Classement virtuel : toutes les compétitions (championnat, critérium, tournois...)", flush=True)
    donnees = ctx.donnees(recuperer_virtuel(client, club, aujourdhui=ctx.aujourdhui, dossier_import=IMPORT))
    resume = verifications.afficher_club(donnees["verification"], "feuilles de match des équipes de Vaires")
    resume = " ; ".join([resume] + verifications.afficher_controle_parties(donnees["controle"]))
    html = generer_html(donnees, ctx.sortie / "classement_virtuel.html", GABARIT_VIRTUEL)
    ctx.virtuels = {j["id"]: j.get("virtuels") for j in donnees.get("joueurs", [])}  # pour la page des résultats
    if not ctx.archive:  # joueurs du club pour le tableau des disponibilités de /paris/
        from . import paris
        paris.memoriser_joueurs(donnees, CACHE / "joueurs_vaires.json")
    # Progression des joueurs : les mêmes parties, cumulées semaine après semaine (rien à télécharger de plus)
    progression = donnees_progression(donnees, ctx.aujourdhui)
    page_progression = generer_html(progression, ctx.sortie / "progression_vaires.html", GABARIT_PROGRESSION)
    # Fiches des joueurs : les mêmes parties encore, un joueur par page (manches, remontées, niveau des adversaires)
    donnees_des_fiches = fiches.donnees_fiches(donnees, progression)
    page_fiches = generer_html(donnees_des_fiches, ctx.sortie / "fiches_vaires.html", GABARIT_FICHES)
    print(f"Fiches des joueurs : {fiches.resume(donnees_des_fiches)}", flush=True)
    return [html, page_progression, page_fiches, *faire_images("image_top_club", donnees, IMPORT, dossier=ctx.images),
            *faire_images("images_virtuel", donnees, dossier=ctx.images),
            *faire_images("images_progression", progression, dossier=ctx.images)], resume


def page_indivs(client, club, ctx):
    """Individuels : poules (critérium...) des joueurs de Vaires et forme de leurs adversaires. Les poules
    sont chiffrées avec le mot de passe du club (MOT_DE_PASSE_CLUB) : sans lui, pas de page."""
    import os

    print("=== Individuels : poules des joueurs de Vaires et forme de leurs adversaires", flush=True)
    mot_de_passe = os.environ.get("MOT_DE_PASSE_CLUB", "")
    if not mot_de_passe:
        return [], "pas de page (mot de passe du club absent : MOT_DE_PASSE_CLUB)"
    try:
        poules = indivs.lire(mot_de_passe)
    except Exception:  # noqa: BLE001 - autre clé : mot de passe du club changé depuis l'enregistrement
        return [], "pas de page (poules illisibles avec ce mot de passe du club : à enregistrer de nouveau)"
    if not poules:
        return [], "pas de page (aucune poule enregistrée : python -m ttvaires.indivs importer)"
    donnees = indivs.recuperer(client, poules, ctx.aujourdhui)
    html = generer_html(donnees, ctx.sortie / "indivs_vaires.html", GABARIT_INDIVS)
    return [html, *faire_images("images_indivs", donnees, dossier=ctx.images)], indivs.resume(donnees)


def page_departement(client, club, ctx, perimetre="tous"):
    """Clubs du 77 : licenciés (sexe, catégories, points) et équipes engagées de chaque club du département ;
    perimetre : joueurs dont les points virtuels sont relus (jeunes, adultes, tous, aucun)."""
    from . import mensuel

    print("=== Clubs du 77 : joueurs et équipes de chaque club du département", flush=True)
    avant = mensuel.References.lire(client).table
    donnees = departement.recuperer_departement(client, club, ctx.aujourdhui, dossier_import=IMPORT, perimetre=perimetre)
    # Valeurs du mois enregistrées pour les pages de Vaires : changées ? (le classement virtuel, fait avant, est alors refait)
    ctx.references_changees = mensuel.References.lire(client).table != avant
    html = generer_html(donnees, ctx.sortie / "departement_77.html", GABARIT_77)
    ctx.donnees_77 = donnees  # pour l'image de la R3 et de la montée en D1 (page_r3), sans rien relire
    # Sauvegarde de la phase (06/12/2026) : toutes les poules du 77 et leurs feuilles de match, gardée en ligne
    from . import sauvegarde
    sauvegardes = sauvegarde.sauvegarder(client, donnees, ctx.sortie, ctx.aujourdhui)
    # Onglet « Phase 2 » : images pour téléphone de la pré-régionale et des montées et descentes (06/12/2026)
    return [html, *faire_images("image_preregionale", donnees, dossier=ctx.images),
            *faire_images("image_montees", donnees, dossier=ctx.images), *sauvegardes], departement.resume(donnees)


def page_r3(client, club, ctx, relire=True):
    """R3 : descentes des équipes du 77 et montée de Vaires 4 en D1 (12/12/2026, suivi_r3.py). relire : seulement les
    poules de R3 avec un club du 77 et celles de D2 (choix « R3 » : rapide) ; sinon les données de la page Clubs du 77
    faite juste avant. Une erreur de calcul ne bloque jamais la mise à jour : l'image de la fois précédente reste."""
    print("=== R3 : descentes des équipes du 77 et montée en D1" + (" (seulement ces poules)" if relire else ""), flush=True)
    try:
        if relire:
            donnees = suivi_r3.recuperer(client, club, ctx.aujourdhui)
        elif getattr(ctx, "donnees_77", None):
            d = ctx.donnees_77
            # N3 et R3 en entier (ajustement de la ligue) : seulement les poules que la page Clubs du 77 n'a pas lues
            autres = suivi_r3.ligue_sans_bloquer(client, club, ctx.aujourdhui, d["poules"], {p["id"] for p in d["poules"]})
            donnees = suivi_r3.analyser(d["poules"] + autres, suivi_r3.nombre_de_poules(d["poules"]), d.get("genere_le"),
                                        d.get("saison"), d.get("phase"))
        else:
            return [], "PAGE NON GÉNÉRÉE (page Clubs du 77 non faite)"
    except ErreurReseau:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"::warning::R3 et montée en D1 : {type(e).__name__} : {e}", flush=True)
        return [], f"PAGE NON GÉNÉRÉE ({type(e).__name__} : {e})"
    print(suivi_r3.texte(donnees), flush=True)
    return faire_images("image_r3", donnees, dossier=ctx.images), suivi_r3.resume(donnees)


def generer_pages(client, club, ctx, a_faire):
    """Fait les pages demandées [(nom, fonction)] dans ctx.sortie. Renvoie (fichiers, bilans)."""
    ctx.sortie.mkdir(parents=True, exist_ok=True)
    pages, bilans = [], []
    for nom, fonction in a_faire:
        try:
            nouvelles, resume = fonction(client, club, ctx)
            pages += nouvelles
            bilans.append((nom, resume, [Path(f).relative_to(ctx.sortie).as_posix() for f in nouvelles]))
        except ErreurReseau as e:
            print(f"\n!!! Page {nom} non générée : {e}\n")
            bilans.append((nom, f"PAGE NON GÉNÉRÉE ({e})", []))
    return pages, bilans


def refaire_avec_les_valeurs_du_mois(client, club, ctx, pages, bilans, resultats=True):
    """Le classement virtuel (et les résultats, qui le reprennent) est fait au début, avec les valeurs du mois
    enregistrées par la page des clubs du 77 du lancement précédent. Quand cette page, faite à la fin, les a
    changées (lecture du lundi, troisième cercle...), ils sont refaits avec elles : une seule mise à jour suffit
    (28/11). Les parties sont déjà en cache : quelques secondes. Une page qui échoue garde sa première version."""
    print("\n=== Valeurs du mois mises à jour par la page des clubs du 77 : classement virtuel"
          + (" et résultats refaits" if resultats else " refait") + " avec elles", flush=True)
    refaire = [("classement virtuel", page_virtuel)] + ([("résultats", page_resultats)] if resultats else [])
    nouvelles, nouveaux_bilans = generer_pages(client, club, ctx, refaire)
    for nom, resume, fichiers in nouveaux_bilans:
        if not resume.startswith("PAGE NON GÉNÉRÉE"):
            bilans = [(nom, resume, fichiers) if b[0] == nom else b for b in bilans]
    return pages + [f for f in nouvelles if f not in pages], bilans


TOUTES_LES_PAGES = [("classement virtuel", page_virtuel), ("résultats", page_resultats), ("rencontres", page_rencontres),
                    ("effectif", page_effectif), ("adversaires", page_adversaires)]


def ecrire_bilan(ctx, debut, bilans):
    """Bilan lu par la publication du site (python -m ttvaires.publier)."""
    (ctx.sortie / "bilan.json").write_text(json.dumps({
        "debut": datetime.fromtimestamp(debut).isoformat(timespec="minutes"),
        "fin": datetime.now().isoformat(timespec="minutes"),
        "pages": [{"nom": nom, "resume": resume, "fichiers": [f for f in fichiers if not f.endswith(".png")],
                   "images": [{"fichier": f, "titre": _titres_images.get(str(ctx.sortie / f), Path(f).stem)}
                              for f in fichiers if f.endswith(".png")]}
                  for nom, resume, fichiers in bilans],
    }, ensure_ascii=False, indent=1), encoding="utf-8")


CHOIX_EN_LIGNE = ("resultats", "effectif", "virtuel", "adversaires", "indivs", "departement", "r3")  # ceux du workflow


def choix_en_ligne(args):
    """Mise à jour en ligne lancée après le PC : la seule page faite sur le PC (option 4 du menu : « virtuel »,
    quelques minutes), sinon « tout » (30/11 : refaire seulement le classement virtuel et l'affiche Top club)."""
    faites = [n for n in CHOIX_EN_LIGNE if getattr(args, n, False)]
    if getattr(args, "rencontres", False) and "resultats" not in faites:
        faites.append("resultats")
    return faites[0] if len(faites) == 1 else "tout"


def main():
    parser = argparse.ArgumentParser(description="Outils du CVTT Vaires (championnat par équipes)")
    parser.add_argument("--adversaires", action="store_true", help="page des adversaires (choix par défaut)")
    parser.add_argument("--resultats", action="store_true",
                        help="résultats des joueurs de Vaires (page + Excel) et feuilles de match des rencontres")
    parser.add_argument("--rencontres", action="store_true", help="feuilles de match des rencontres de Vaires seulement")
    parser.add_argument("--effectif", action="store_true", help="effectif de Vaires : brûlages par joueur et par équipe")
    parser.add_argument("--virtuel", action="store_true", help="classement virtuel du club, toutes compétitions")
    parser.add_argument("--indivs", action="store_true",
                        help="individuels : poules des joueurs de Vaires et forme de leurs adversaires (mot de passe du club)")
    parser.add_argument("--departement", action="store_true",
                        help="clubs du 77 : joueurs (sexe, catégories, points) et équipes engagées de chaque club")
    parser.add_argument("--r3", action="store_true",
                        help="R3 : descentes des équipes du 77 et montée de Vaires 4 en D1 (relit seulement ces poules : rapide)")
    parser.add_argument("--virtuels-77", choices=list(departement.PERIMETRES), default="tous",
                        help="clubs du 77 : joueurs dont les parties sont relues (mise à jour en ligne ; une fois par "
                             "semaine au plus ; défaut : tous ; les autres gardent leur dernière lecture)")
    parser.add_argument("--demo", action="store_true", help="page des adversaires avec des données fictives")
    parser.add_argument("--hors-ligne", action="store_true",
                        help="n'utilise que les pages déjà téléchargées (refaire pages et images en 30 s, sans envoi au site)")
    parser.add_argument("--paralleles", type=int, default=2, help="requêtes simultanées (défaut : 2)")
    parser.add_argument("--club", default=CLUB_VAIRES, help="numéro FFTT du club (défaut : Vaires)")
    parser.add_argument("--pas-de-navigateur", action="store_true", help="n'ouvre pas les pages à la fin")
    parser.add_argument("--pingpocket-cache", action="store_true",
                        help="n'interroge pas pingpocket.fr : seules les pages déjà en cache servent (mise à jour en ligne)")
    parser.add_argument("--sans-envoi", action="store_true", help="n'envoie pas les données au site (téléphone)")
    parser.add_argument("--tous-les-historiques", action="store_true",
                        help="adversaires : lit d'un coup tous les historiques manquants (meilleur classement), sans limite")
    args = parser.parse_args()

    debut = time.time()
    SORTIE.mkdir(exist_ok=True)
    IMPORT.mkdir(exist_ok=True)
    if args.demo:
        donnees = donnees_demo()
        enrichir(donnees)
        pages = [generer_html(donnees, SORTIE / "vaires_demo.html")]
    else:
        client = Client(CACHE, paralleles=args.paralleles, hors_ligne=args.hors_ligne,
                        sites_cache_seul={"www.pingpocket.fr"} if args.pingpocket_cache else ())
        compte_fftt.connecter(client)  # l'API de la FFTT demande une connexion (compte licencié)
        a_faire = []
        if args.virtuel:  # d'abord : la page des résultats reprend le classement virtuel du club
            a_faire.append(("classement virtuel", page_virtuel))
        if args.resultats:
            a_faire.append(("résultats", page_resultats))
        if args.resultats or args.rencontres:
            a_faire.append(("rencontres", page_rencontres))
        if args.effectif:
            a_faire.append(("effectif", page_effectif))
        if args.indivs:
            a_faire.append(("individuels", page_indivs))
        if args.adversaires or not (args.resultats or args.rencontres or args.effectif or args.virtuel or args.indivs
                                    or args.departement or args.r3):
            a_faire.append(("adversaires", lambda c, club, ctx: page_adversaires(c, club, ctx, args.tous_les_historiques)))
        if args.departement:  # en dernier : la lecture des parties des jeunes (API FFTT) ne retarde ni ne gêne les autres pages
            a_faire.append(("clubs du 77", lambda c, club, ctx: page_departement(c, club, ctx, args.virtuels_77)))
        if args.departement or args.r3:  # avec la page Clubs du 77 : ses données, sans rien relire
            a_faire.append(("R3 et montée en D1", lambda c, club, ctx: page_r3(c, club, ctx, relire=not args.departement)))
        ctx = Contexte()
        pages, bilans = generer_pages(client, args.club, ctx, a_faire)
        if args.virtuel and args.departement and getattr(ctx, "references_changees", False):
            pages, bilans = refaire_avec_les_valeurs_du_mois(client, args.club, ctx, pages, bilans, args.resultats)
        print(f"Pages téléchargées : {client.nb_telecharges}, reprises du cache : {client.nb_cache}")
        # Hors ligne, rien n'a été lu de nouveau : rien à envoyer au site.
        envoi = None if args.sans_envoi or args.pingpocket_cache or args.hors_ligne else synchro.apres_lancement(choix_en_ligne(args))
        print("\n=== Bilan des vérifications ===")
        if args.hors_ligne:
            print("  (sans téléchargement : pages et images refaites avec les données du dernier lancement ;\n"
                  "   un résultat paru depuis n'y est pas, même si tout est marqué présent)")
        for nom, resume, _ in bilans:
            print(f"  {nom} : {resume}")
        if envoi:
            print(f"  site (téléphone) : {envoi}")
        print()
        ecrire_bilan(ctx, debut, bilans)

    for chemin in pages:
        if Path(chemin).suffix != ".png":
            print(f"Fichier généré : {chemin}")
    print(f"Terminé en {round(time.time() - debut)} s.")
    if not args.pas_de_navigateur:
        for chemin in pages:
            if Path(chemin).suffix == ".html":
                webbrowser.open(Path(chemin).as_uri())


if __name__ == "__main__":
    main()
