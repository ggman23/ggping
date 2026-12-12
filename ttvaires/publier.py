"""Publication des pages sur un site (GitHub Pages), consultables depuis un téléphone.

Les pages contiennent des données personnelles (dont celles de mineurs) : elles sont publiées
**chiffrées** (AES-256-GCM, clé tirée du mot de passe par PBKDF2-SHA256). Le site est public,
mais une page n'est lisible qu'avec le mot de passe, saisi dans le navigateur ; rien n'est
déchiffré sur le serveur. La page d'accueil, elle, ne contient que les dates de mise à jour et
le bilan des vérifications (aucun nom de joueur).

Utilisé par le workflow GitHub Actions (.github/workflows/mise-a-jour.yml) :
  python -m ttvaires.publier --recuperer URL_DU_SITE   # reprend les pages déjà en ligne
  python -m ttvaires.publier                           # chiffre les pages de sortie/ dans site/
  python -m ttvaires.publier --republier               # « Publication seule » : rien de nouveau à chiffrer,
                                                       # le site repris est republié (accueil refait)
Le mot de passe est lu dans la variable d'environnement MOT_DE_PASSE_SITE.
"""

import argparse
import base64
import gzip
import hashlib
import json
import re
import os
import sys
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
GABARIT_VERROU = Path(__file__).with_name("gabarit_verrou.html")
GABARIT_ACCUEIL = Path(__file__).with_name("gabarit_accueil.html")

SEL = "cvtt-vaires-ggping-v1"  # public : sert seulement à ce que la clé soit propre à ce site
ITERATIONS = 310_000
WORKFLOW = "mise-a-jour.yml"

# Fichier produit dans sortie/ -> (fichier publié, titre, description)
PUBLIES = {
    "vaires.html": ("adversaires.html", "Adversaires", "Effectifs, brûlages et compositions probables des adversaires, calendrier, vérifications"),
    "resultats_vaires.html": ("resultats.html", "Résultats des joueurs", "Points gagnés ou perdus à chaque journée de championnat"),
    "resultats_vaires.xlsx": ("resultats_vaires.xlsx.chiffre", "Résultats (Excel)", "Classeur à télécharger"),
    "rencontres_vaires.html": ("rencontres.html", "Feuilles de match", "Chaque rencontre de Vaires : parties, joueurs et scores des manches"),
    "doubles_vaires.html": ("doubles.html", "Doubles et points pour le club", "Points gagnés pour le club (simples + doubles), meilleures paires, meilleurs joueurs de double, bilan de chaque équipe"),
    "classements_vaires.html": ("classements.html", "Classements des poules", "La poule de chaque équipe de Vaires : points, victoires, nuls, défaites"),
    "effectif_vaires.html": ("effectif.html", "Effectif et brûlages", "Joueurs de Vaires : équipes jouées, brûlés et possibles par équipe"),
    "classement_virtuel.html": ("classement_virtuel.html", "Classement virtuel", "Toutes compétitions, meilleures perfs et pires contres"),
    "progression_vaires.html": ("progression.html", "Progression des joueurs", "Points virtuels semaine après semaine : qui progresse, qui régresse, comparaison"),
    "fiches_vaires.html": ("fiches.html", "Fiches des joueurs", "Tout sur un joueur : courbe, manches (3, 4 ou 5), remontées, bilan selon le niveau de l'adversaire"),
    "departement_77.html": ("77.html", "Clubs du 77", "Joueurs, catégories, niveau et équipes de chaque club de Seine-et-Marne"),
    "indivs_vaires.html": ("indivs.html", "Individuels", "Poules du critérium des joueurs de Vaires et forme de leurs adversaires"),
    "paris_vaires.html": ("paris.html", "Championnat de Paris", "Poules, calendrier et joueurs des clubs adverses des trois équipes"),
    "jeunes_vaires.html": ("jeunes.html", "Championnat des jeunes", "Poules, calendrier et jeunes des clubs adverses des équipes −15 et −13 ans"),
}

# Images à partager rangées à part (et non avec la page qui les produit)
GROUPES_A_PART = {"recap_": "récapitulatif", "programme_": "programme", "paris_": "paris", "jeunes_": "jeunes", "classements_": "classements",
                  "progression_": "progression", "preregionale_": "pré-régionale", "montees_": "pré-régionale", "doubles_": "doubles",
                  "r3_": "pré-régionale"}


class ErreurPublication(Exception):
    pass


# ---------------------------------------------------------------------------
# Chiffrement
# ---------------------------------------------------------------------------

def cle(mot_de_passe):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), SEL.encode("utf-8"), ITERATIONS, 32)


def chiffrer(donnees, cle_):
    """Données compressées puis chiffrées : vecteur d'initialisation (12 octets) + chiffré + étiquette."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    iv = os.urandom(12)
    return iv + AESGCM(cle_).encrypt(iv, gzip.compress(donnees, mtime=0), None)


def dechiffrer(brut, cle_):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return gzip.decompress(AESGCM(cle_).decrypt(brut[:12], brut[12:], None))


def page_verrouillee(html, titre, cle_):
    """Page HTML qui demande le mot de passe puis affiche la page d'origine (déchiffrée dans le navigateur)."""
    return page_verrouillee_chiffree(chiffrer(html.encode("utf-8"), cle_), titre)


CONSIGNE_CLUB = "Page réservée au CVTT Vaires : entre le mot de passe du club."


def page_verrouillee_chiffree(chiffre, titre, stockage="cvtt-vaires-cle", consigne=CONSIGNE_CLUB):
    """Comme page_verrouillee, pour une page déjà chiffrée (vecteur + chiffré, voir chiffrer).
    `stockage` : où le navigateur garde la clé (« se souvenir ») ; celle de l'espace club
    (cvtt-vaires-cle-club) ouvre directement une page du club à qui y est déjà entré."""
    return (GABARIT_VERROU.read_text(encoding="utf-8")
            .replace("__TITRE__", titre).replace("__CONSIGNE__", consigne).replace("__SEL__", SEL).replace("__STOCKAGE__", stockage)
            .replace("__ITERATIONS__", str(ITERATIONS)).replace("__CHIFFRE__", base64.b64encode(chiffre).decode("ascii")))


# ---------------------------------------------------------------------------
# Construction du site
# ---------------------------------------------------------------------------

def recuperer(url, site):
    """Reprend les fichiers déjà en ligne : une page qui n'est pas régénérée reste publiée."""
    import requests

    site.mkdir(parents=True, exist_ok=True)
    url = url.rstrip("/") + "/"
    try:
        r = requests.get(url + "etat.json", timeout=60)
        r.raise_for_status()
        etat = r.json()
    except (requests.RequestException, ValueError) as e:
        print(f"Aucun site précédent récupéré ({e}) : premier déploiement ?")
        return
    (site / "etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    for nom in etat.get("fichiers", []):
        try:
            r = requests.get(url + nom, timeout=120)
            r.raise_for_status()
            (site / nom).parent.mkdir(parents=True, exist_ok=True)
            (site / nom).write_bytes(r.content)
            print(f"Repris du site : {nom}")
        except requests.RequestException as e:
            print(f"  ! {nom} non repris : {e}")


def publier(sortie, site, mot_de_passe, depot="", branche="", archive=None):
    """Chiffre les fichiers produits par le dernier lancement et écrit l'accueil et etat.json.
    `archive` : pour le petit site d'une journée archivée (titre, date de référence, lien de retour)."""
    if not mot_de_passe:
        raise ErreurPublication(
            "Mot de passe absent : ajoutez le secret MOT_DE_PASSE_SITE dans les réglages du dépôt GitHub "
            "(Settings > Secrets and variables > Actions). Rien n'est publié sans mot de passe.")
    bilan = json.loads((sortie / "bilan.json").read_text(encoding="utf-8"))
    site.mkdir(parents=True, exist_ok=True)
    fichier_etat = site / "etat.json"
    etat = json.loads(fichier_etat.read_text(encoding="utf-8")) if fichier_etat.exists() else {}
    etat.setdefault("pages", {})
    etat.setdefault("images", {})
    cle_ = cle(mot_de_passe)

    for page in bilan["pages"]:
        for nom in page["fichiers"]:
            if Path(nom).name.startswith("sauvegarde_77_"):  # sauvegarde d'une phase (sauvegarde.py) : gardée d'une saison à l'autre
                publier_sauvegarde(sortie / nom, bilan["fin"], site, etat, cle_)
                continue
            if nom not in PUBLIES:
                continue
            publie, titre, description = PUBLIES[nom]
            donnees = (sortie / nom).read_bytes()
            if publie.endswith(".html"):
                (site / publie).write_text(page_verrouillee(donnees.decode("utf-8"), titre, cle_), encoding="utf-8")
            else:
                (site / publie).write_bytes(chiffrer(donnees, cle_))
            etat["pages"][publie] = {"titre": titre, "description": description, "date": bilan["fin"],
                                     "verification": page["resume"], "telechargement": not publie.endswith(".html"),
                                     "nom_telecharge": nom}
            print(f"Publié (chiffré) : {publie}")
        publier_images(page, bilan["fin"], sortie, site, etat, cle_)

    etat.update({
        "depot": depot, "branche": branche, "workflow": WORKFLOW, "sel": SEL, "iterations": ITERATIONS,
        "derniere_maj": {"debut": bilan["debut"], "fin": bilan["fin"],
                         "bilans": [{"nom": p["nom"], "resume": p["resume"]} for p in bilan["pages"]]},
    })
    if archive:
        etat["archive"] = archive
    return ecrire_etat(site, etat)


def publier_sauvegarde(fichier, date, site, etat, cle_):
    """Sauvegarde d'une phase des clubs du 77 (sauvegarde.py), chiffrée sous sauvegardes/ : comme une page à télécharger
    (accueil du site), reprise à chaque mise à jour ; celle d'une phase passée reste telle quelle."""
    m = re.match(r"sauvegarde_77_(\d{4}-\d{4})-P(\d)\.json\.gz$", fichier.name)
    if not m or not fichier.exists():
        return
    publie = f"sauvegardes/{fichier.name}.chiffre"
    (site / publie).parent.mkdir(parents=True, exist_ok=True)
    (site / publie).write_bytes(chiffrer(fichier.read_bytes(), cle_))
    etat["pages"][publie] = {"titre": f"Sauvegarde des clubs du 77 · {m[1]} phase {m[2]}",
                             "description": "Toutes les poules du 77, leurs rencontres et leurs feuilles de match ; clubs et joueurs "
                                            "(JSON compressé : python -m ttvaires.sauvegarde lire)",
                             "date": date, "verification": "", "telechargement": True, "nom_telecharge": fichier.name}
    print(f"Publié (chiffré) : {publie} ({(site / publie).stat().st_size // 1024} Ko)")


def ecrire_etat(site, etat):
    """etat.json (avec la liste de tous les fichiers en ligne, archives comprises : ils sont repris
    à chaque mise à jour) et la page d'accueil."""
    archives = [f for a in etat.get("archives", {}).values() for f in a.get("fichiers", [])]
    etat["fichiers"] = sorted({n for n in [*etat.get("pages", {}), *etat.get("images", {}), *archives] if (site / n).exists()})
    (site / "etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    js = json.dumps(etat, ensure_ascii=False).replace("<", "\\u003c")
    (site / "index.html").write_text(GABARIT_ACCUEIL.read_text(encoding="utf-8").replace("__ETAT_JSON__", js),
                                     encoding="utf-8")
    (site / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return etat


def republier(site):
    """« Publication seule » (mise à jour sans rien relire) : les pages reprises du site en ligne sont
    gardées telles quelles, avec leur date ; l'accueil est refait avec le gabarit du jour. Les étapes
    suivantes refont l'espace club (documents des rubriques ajoutés depuis) et les copies."""
    fichier_etat = site / "etat.json"
    if not fichier_etat.exists():
        raise ErreurPublication("Aucun site en ligne à reprendre : lancez d'abord une mise à jour « Tout ».")
    etat = json.loads(fichier_etat.read_text(encoding="utf-8"))
    etat.update({"workflow": WORKFLOW, "sel": SEL, "iterations": ITERATIONS})
    etat = ecrire_etat(site, etat)
    print(f"Publication seule : {len(etat['fichiers'])} fichier(s) repris du site en ligne, rien n'est relu.")
    return etat


def publier_images(page, date, sortie, site, etat, cle_):
    """Images PNG d'une page : celles du lancement précédent pour cette page sont remplacées
    (leur nombre et leurs noms peuvent changer d'une fois à l'autre : J3 puis J4...)."""
    if page["resume"].startswith("PAGE NON GÉNÉRÉE"):
        return  # on garde les images de la fois précédente
    for publie in [n for n, i in etat["images"].items() if i.get("page", i.get("groupe")) == page["nom"]]:
        (site / publie).unlink(missing_ok=True)
        del etat["images"][publie]
    for ordre, image in enumerate(page.get("images", [])):
        nom = image["fichier"]
        if not (sortie / nom).exists():  # effacée depuis par une autre étape : signalée, sans bloquer la publication
            print(f"  ! image introuvable, non publiée : {nom}", flush=True)
            continue
        publie = f"images/{Path(nom).name}.chiffre"
        (site / publie).parent.mkdir(parents=True, exist_ok=True)
        (site / publie).write_bytes(chiffrer((sortie / nom).read_bytes(), cle_))
        # Le récapitulatif de la journée et les classements des poules ont leur propre section, en tête des images
        groupe = next((g for debut, g in GROUPES_A_PART.items() if Path(nom).name.startswith(debut)), page["nom"])
        etat["images"][publie] = {"titre": image["titre"], "groupe": groupe, "page": page["nom"], "ordre": ordre,
                                  "date": date, "nom_telecharge": Path(nom).name}
    if page.get("images"):
        print(f"Publié (chiffré) : {len(page['images'])} image(s) « {page['nom']} »")


def main():
    parser = argparse.ArgumentParser(description="Publication du site (pages chiffrées)")
    parser.add_argument("--sortie", default=str(RACINE / "sortie"), help="dossier des pages générées")
    parser.add_argument("--site", default=str(RACINE / "site"), help="dossier du site à publier")
    parser.add_argument("--recuperer", metavar="URL", help="reprendre d'abord les fichiers du site en ligne")
    parser.add_argument("--republier", action="store_true",
                        help="publication seule : republier le site repris, sans nouvelle page (rien n'est relu)")
    args = parser.parse_args()
    site = Path(args.site)
    if args.recuperer:
        recuperer(args.recuperer, site)
        return
    try:
        if args.republier:
            republier(site)
        else:
            publier(Path(args.sortie), site, os.environ.get("MOT_DE_PASSE_SITE", ""),
                    os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_REF_NAME", ""))
    except ErreurPublication as e:
        print(f"!!! {e}")
        sys.exit(1)
    print(f"Site prêt dans {site} ({datetime.now():%d/%m/%Y %H:%M})")


if __name__ == "__main__":
    main()
