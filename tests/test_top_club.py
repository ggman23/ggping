"""Affiche « TOP CLUB » du classement virtuel (données fictives)."""

import json

import pytest

PIL = pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from ttvaires import top_club  # noqa: E402


def _joueur(prenom, nom, sexe, virtuels):
    return {"prenom": prenom, "nom": nom, "sexe": sexe, "virtuels": virtuels}


def _donnees(n=40):
    joueurs = [_joueur("Paul", "MOREAU", "M", 1420.25), _joueur("Léa", "GIRARD", "F", 911.25), _joueur("Tom", "ROUX", "M", 977),
               _joueur("Inès", "FAURE", "F", 500), _joueur("Hugo", "BLANC", "M", None)]  # sans points virtuels : absent
    joueurs += [_joueur("Noé", f"NOM{i}", "M", 600 - i) for i in range(n)]
    return {"club": {"nom": "CVTT VAIRES"}, "genere_le": "2026-11-29T10:00", "joueurs": joueurs}


def test_valeurs_et_noms():
    # Une décimale au plus, arrondi au-dessus à la moitié (comme la FFTT), sans espace des milliers
    assert [top_club.valeur(x) for x in (1420.25, 911.25, 977, 500.0, 528.5)] == ["1420,3", "911,3", "977", "500", "528,5"]
    assert top_club.nom_affiche(_joueur("Paul", "MOREAU", "M", 1)) == "Paul MOREAU"


def _fond(dossier):
    """Image de la salle fictive dans un dossier import (la vraie n'est pas dans le dépôt)."""
    dossier.mkdir(exist_ok=True)
    Image.new("RGB", (60, 60), (40, 120, 60)).save(dossier / "fond_top_club.png")
    return dossier / "fond_top_club.png"


def test_page_de_l_affiche_autonome(tmp_path):
    """Page photographiée par le navigateur : polices, fond, logo et données intégrés ; podium puis liste dans l'ordre."""
    d = _donnees(5)
    joueurs = sorted((j for j in d["joueurs"] if j["virtuels"] is not None), key=lambda j: -j["virtuels"])
    html = top_club.page_html(joueurs, "29/11/2026", "CVTT VAIRES", _fond(tmp_path / "import"), top_club.LOGO_FOURNI)
    assert "__" not in html.split("<script>")[0].replace("__POLICE", "")  # aucun emplacement oublié
    assert all(x not in html for x in ("__FOND__", "__LOGO__", "__DONNEES__", "__POLICE_TITRE__", "__POLICE_GRAS__"))
    donnees = json.loads(html.split("const D = ", 1)[1].split(";\n", 1)[0])
    assert donnees["podium"] == [["Paul MOREAU", "1420,3", False], ["Tom ROUX", "977", False], ["Léa GIRARD", "911,3", True]]
    assert donnees["joueurs"][0] == ["Noé NOM0", "600", False] and donnees["joueurs"][-1] == ["Inès FAURE", "500", True]
    assert donnees["debut"] == 4 and donnees["date"] == "29/11/2026"


def test_fond_du_dossier_import(tmp_path, monkeypatch):
    assert top_club.fond_de_l_affiche(tmp_path) is None and top_club.fond_de_l_affiche(None) is None
    assert top_club.fond_de_l_affiche(tmp_path / "import") is None
    fond = _fond(tmp_path / "import")
    assert top_club.fond_de_l_affiche(tmp_path / "import") == fond
    # Sans image de la salle : la version simple, même avec un navigateur
    monkeypatch.setattr(top_club, "navigateur", lambda: "/inexistant/chrome")
    [(chemin, _)] = top_club.image_top_club(_donnees(), tmp_path / "vide", tmp_path)
    assert Image.open(chemin).size == (top_club.L, top_club.H)


def test_sans_navigateur_version_simple(tmp_path, monkeypatch):
    monkeypatch.setattr(top_club, "navigateur", lambda: None)
    [(chemin, titre)] = top_club.image_top_club(_donnees(), None, tmp_path)
    assert chemin.name == "top_club.png" and titre == "Top club · classement au 29/11/2026 (affiche à imprimer)"
    assert Image.open(chemin).size == (top_club.L, top_club.H)
    assert top_club.image_top_club({"joueurs": [_joueur("A", "B", "M", None)]}, None, tmp_path) == []


@pytest.mark.skipif(top_club.navigateur() is None, reason="pas de navigateur (Chrome, Chromium, Edge) sur cette machine")
def test_avec_le_navigateur_a4_double_resolution(tmp_path):
    _fond(tmp_path / "import")
    [(chemin, _)] = top_club.image_top_club(_donnees(), tmp_path / "import", tmp_path)
    assert Image.open(chemin).size == (1654, 2340)


def test_affiche_par_le_chemin_de_la_mise_a_jour(tmp_path, monkeypatch):
    from ttvaires import __main__ as m
    monkeypatch.setattr(top_club, "navigateur", lambda: None)
    d = {"club": {"nom": "CVTT VAIRES"}, "genere_le": "2026-11-29T10:00", "joueurs": [_joueur("Paul", "MOREAU", "M", 1000)]}
    [chemin] = m.faire_images("image_top_club", d, None, dossier=tmp_path)
    assert m._titres_images[str(chemin)].startswith("Top club · ")


def test_nom_de_l_image_tolerant(tmp_path):
    """« fond_top_club.png.png » (Windows qui cache les extensions) ou « fond_top_club (1).jpg » sont reconnus."""
    for nom in ("fond_top_club.png.png", "Fond_Top_Club (1).jpg"):
        d = tmp_path / nom.replace(".", "_")
        d.mkdir()
        Image.new("RGB", (10, 10)).save(d / nom, "PNG")
        assert top_club.fond_de_l_affiche(d) == d / nom
    autre = tmp_path / "autre"
    autre.mkdir()
    Image.new("RGB", (10, 10)).save(autre / "fond_top_club_ancien.png")
    assert top_club.fond_de_l_affiche(autre) is None


def test_qr_code_a_la_place_du_logo_de_droite():
    """02/12/2026 : à droite du titre, un QR code vers l'espace club du site de statistiques (à la place du second logo)."""
    import pytest
    from PIL import Image
    gabarit = top_club.GABARIT.read_text(encoding="utf-8")
    assert gabarit.count('class="logo"') == 1 and gabarit.count('class="qr"') == 1 and "__QR__" in gabarit
    assert top_club.ADRESSE_QR == "https://ggping-pap.pages.dev/club/"
    assert "voir GG ou Titi" in gabarit  # légende sous le QR code : à qui demander le mot de passe
    assert Image.open(top_club.QR).size[0] == Image.open(top_club.QR).size[1]
    html = top_club.page_html([], "29/11/2026", "CVTT VAIRES", top_club.LOGO_FOURNI, top_club.LOGO_FOURNI)
    assert "__QR__" not in html and html.count("data:image/png;base64,") >= 2
    cv2 = pytest.importorskip("cv2")  # lecture du QR code, si OpenCV est installé
    texte, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(top_club.QR)))
    assert texte == top_club.ADRESSE_QR
