"""Publication du site : pages chiffrées, pages non régénérées conservées, rien sans mot de passe."""

import base64
import json
import re

import pytest

from ttvaires import publier


def _crypto():
    """La publication a besoin de la bibliothèque cryptography (installée par le workflow GitHub)."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
    except BaseException:  # absente, ou installation cassée
        pytest.skip("bibliothèque cryptography indisponible")


def _sortie(tmp_path, pages):
    sortie = tmp_path / "sortie"
    sortie.mkdir()
    for nom, contenu in pages.items():
        (sortie / nom).write_bytes(contenu)
    (sortie / "bilan.json").write_text(json.dumps({
        "debut": "2026-10-18T09:00", "fin": "2026-10-18T09:05",
        "pages": [{"nom": "résultats", "resume": "tous les résultats sont là", "fichiers": list(pages)}]}))
    return sortie


def test_page_chiffree_et_dechiffrable():
    _crypto()
    cle = publier.cle("mot de passe du club")
    page = publier.page_verrouillee("<h1>GUITTON Marc 1410</h1>", "Résultats", cle)
    assert "GUITTON" not in page and "noindex" in page and "Résultats" in page
    chiffre = re.search(r'<script id="chiffre" type="text/plain">([^<]+)</script>', page)[1]
    assert publier.dechiffrer(base64.b64decode(chiffre), cle) == "<h1>GUITTON Marc 1410</h1>".encode()
    with pytest.raises(Exception):
        publier.dechiffrer(base64.b64decode(chiffre), publier.cle("autre"))


def test_publication_garde_les_pages_non_regenerees(tmp_path):
    _crypto()
    site = tmp_path / "site"
    site.mkdir()
    (site / "adversaires.html").write_text("ancienne page chiffrée")
    (site / "etat.json").write_text(json.dumps({
        "pages": {"adversaires.html": {"titre": "Adversaires", "date": "2026-10-11T08:00", "verification": "ok"}},
        "fichiers": ["adversaires.html"]}))
    sortie = _sortie(tmp_path, {"resultats_vaires.html": "<p>DELOBELLE 823</p>".encode(), "resultats_vaires.xlsx": b"PK\x03\x04xlsx"})

    etat = publier.publier(sortie, site, "secret", "ggman23/ggping", "principale")

    assert etat["fichiers"] == ["adversaires.html", "resultats.html", "resultats_vaires.xlsx.chiffre"]
    assert etat["pages"]["adversaires.html"]["date"] == "2026-10-11T08:00"  # reprise telle quelle
    assert etat["pages"]["resultats.html"]["verification"] == "tous les résultats sont là"
    assert etat["pages"]["resultats_vaires.xlsx.chiffre"]["telechargement"]
    assert publier.dechiffrer((site / "resultats_vaires.xlsx.chiffre").read_bytes(), publier.cle("secret")) == b"PK\x03\x04xlsx"
    assert "DELOBELLE" not in (site / "resultats.html").read_text()
    accueil = (site / "index.html").read_text()
    assert '"depot": "ggman23/ggping"' in accueil and "DELOBELLE" not in accueil
    assert (site / "robots.txt").read_text().endswith("Disallow: /\n")


def test_rien_n_est_publie_sans_mot_de_passe(tmp_path):
    sortie = _sortie(tmp_path, {"resultats_vaires.html": b"<p>donnees</p>"})
    with pytest.raises(publier.ErreurPublication, match="MOT_DE_PASSE_SITE"):
        publier.publier(sortie, tmp_path / "site", "")
    assert not (tmp_path / "site").exists()


def test_images_publiees_et_remplacees_a_chaque_lancement(tmp_path):
    _crypto()
    sortie, site = tmp_path / "sortie", tmp_path / "site"
    (sortie / "images").mkdir(parents=True)

    def lancer(noms, fin):
        for n in noms:
            (sortie / "images" / n).write_bytes(b"\x89PNG" + n.encode())
        (sortie / "bilan.json").write_text(json.dumps({"debut": fin, "fin": fin, "pages": [
            {"nom": "résultats", "resume": "ok", "fichiers": [],
             "images": [{"fichier": f"images/{n}", "titre": n} for n in noms]}]}))
        return publier.publier(sortie, site, "secret")

    lancer(["resultats_J3.png", "resultats_cumul.png"], "2026-10-18T09:00")
    etat = lancer(["resultats_J4.png", "resultats_cumul.png"], "2026-11-08T09:00")
    assert sorted(etat["images"]) == ["images/resultats_J4.png.chiffre", "images/resultats_cumul.png.chiffre"]
    assert not (site / "images" / "resultats_J3.png.chiffre").exists()
    assert "images/resultats_J4.png.chiffre" in etat["fichiers"]
    assert publier.dechiffrer((site / "images" / "resultats_J4.png.chiffre").read_bytes(), publier.cle("secret")) \
        == b"\x89PNGresultats_J4.png"
    assert etat["images"]["images/resultats_cumul.png.chiffre"]["nom_telecharge"] == "resultats_cumul.png"


def test_recapitulatif_dans_sa_propre_section_et_remplace(tmp_path):
    _crypto()
    sortie, site = tmp_path / "sortie", tmp_path / "site"
    (sortie / "images").mkdir(parents=True)

    def lancer(noms, fin):
        for n in noms:
            (sortie / "images" / n).write_bytes(b"\x89PNG")
        (sortie / "bilan.json").write_text(json.dumps({"debut": fin, "fin": fin, "pages": [
            {"nom": "rencontres", "resume": "ok", "fichiers": [],
             "images": [{"fichier": f"images/{n}", "titre": n} for n in noms]}]}))
        return publier.publier(sortie, site, "secret")

    etat = lancer(["recap_J3.png", "rencontres_J3_V1.png"], "2026-10-18T09:00")
    assert etat["images"]["images/recap_J3.png.chiffre"]["groupe"] == "récapitulatif"
    assert etat["images"]["images/rencontres_J3_V1.png.chiffre"]["groupe"] == "rencontres"
    etat = lancer(["recap_J4.png", "rencontres_J4_V1.png"], "2026-11-08T09:00")  # journée suivante
    assert sorted(etat["images"]) == ["images/recap_J4.png.chiffre", "images/rencontres_J4_V1.png.chiffre"]


def test_classements_des_poules_page_et_image_a_part(tmp_path):
    _crypto()
    sortie, site = tmp_path / "sortie", tmp_path / "site"
    (sortie / "images").mkdir(parents=True)
    (sortie / "vaires.html").write_text("<p>adversaires</p>", encoding="utf-8")
    (sortie / "classements_vaires.html").write_text("<p>classements</p>", encoding="utf-8")
    for n in ("classements_poules.png", "adversaires_V1.png"):
        (sortie / "images" / n).write_bytes(b"\x89PNG")
    (sortie / "bilan.json").write_text(json.dumps({"debut": "2026-10-20T08:00", "fin": "2026-10-20T08:05", "pages": [
        {"nom": "adversaires", "resume": "ok", "fichiers": ["vaires.html", "classements_vaires.html"],
         "images": [{"fichier": f"images/{n}", "titre": n} for n in ("classements_poules.png", "adversaires_V1.png")]}]}))
    etat = publier.publier(sortie, site, "secret")
    assert etat["pages"]["classements.html"]["titre"] == "Classements des poules"
    assert etat["pages"]["classements.html"]["nom_telecharge"] == "classements_vaires.html"
    assert etat["images"]["images/classements_poules.png.chiffre"]["groupe"] == "classements"
    assert etat["images"]["images/classements_poules.png.chiffre"]["page"] == "adversaires"
    assert etat["images"]["images/adversaires_V1.png.chiffre"]["groupe"] == "adversaires"


def test_publication_seule_sans_rien_relire(tmp_path):
    """« Publication seule » : les pages reprises du site en ligne restent telles quelles (date, bilan),
    l'accueil est refait ; sans site à reprendre, rien n'est publié."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "adversaires.html").write_text("page chiffrée")
    (site / "images").mkdir()
    (site / "images" / "programme_equipes.png.chiffre").write_bytes(b"image")
    etat = {"pages": {"adversaires.html": {"titre": "Adversaires", "date": "2026-11-21T09:25", "verification": "ok"}},
            "images": {"images/programme_equipes.png.chiffre": {"titre": "Programme", "groupe": "programme"}},
            "depot": "ggman23/ggping", "branche": "b", "derniere_maj": {"fin": "2026-11-21T09:30", "bilans": []}}
    (site / "etat.json").write_text(json.dumps(etat))
    nouvel = publier.republier(site)
    assert nouvel["fichiers"] == ["adversaires.html", "images/programme_equipes.png.chiffre"]
    assert nouvel["pages"] == etat["pages"] and nouvel["derniere_maj"] == etat["derniere_maj"]
    assert (site / "adversaires.html").read_text() == "page chiffrée"
    assert '"depot": "ggman23/ggping"' in (site / "index.html").read_text()
    with pytest.raises(publier.ErreurPublication, match="Tout"):
        publier.republier(tmp_path / "vide")


def test_choix_publication_seule_dans_le_workflow_et_l_accueil():
    from pathlib import Path

    racine = Path(publier.__file__).resolve().parent.parent
    workflow = (racine / ".github" / "workflows" / "mise-a-jour.yml").read_text(encoding="utf-8")
    assert "departement, r3, publication]" in workflow and "python -m ttvaires.publier --republier" in workflow
    # rien n'est relu ni archivé : ces deux étapes sont sautées
    for etape in ("Récupération des données", "Archives des journées passées"):
        assert f"- name: {etape}\n        if: ${{{{ inputs.pages != 'publication' }}}}" in workflow
    assert '<option value="publication">' in (racine / "ttvaires" / "gabarit_accueil.html").read_text(encoding="utf-8")


def test_images_de_paris_gardees_et_image_manquante_signalee(tmp_path, capsys):
    """28/11 : l'infographie de Paris n'efface plus les autres images paris_ (faites avant elle), et une image
    effacée entre-temps est signalée au lieu de bloquer toute la publication. Images de Paris : groupe « paris »."""
    _crypto()
    pytest.importorskip("PIL")
    from ttvaires import images

    sortie, site = tmp_path / "sortie", tmp_path / "site"
    (sortie / "images").mkdir(parents=True)
    (sortie / "images" / "paris_resultats_J1.png").write_bytes(b"\x89PNG")
    images.image_paris(sortie / "images")
    assert (sortie / "images" / "paris_resultats_J1.png").exists() and (sortie / "images" / "paris_infographie.png").exists()
    (sortie / "bilan.json").write_text(json.dumps({"debut": "2026-11-28T09:00", "fin": "2026-11-28T09:30", "pages": [
        {"nom": "résultats", "resume": "ok", "fichiers": [], "images": [
            {"fichier": "images/paris_resultats_J1.png", "titre": "Paris · Résultats J1"},
            {"fichier": "images/paris_resultats_cumul.png", "titre": "Paris · Résultats : cumul"}]}]}))
    etat = publier.publier(sortie, site, "secret")
    assert list(etat["images"]) == ["images/paris_resultats_J1.png.chiffre"]
    assert etat["images"]["images/paris_resultats_J1.png.chiffre"]["groupe"] == "paris"
    assert "image introuvable, non publiée : images/paris_resultats_cumul.png" in capsys.readouterr().out
