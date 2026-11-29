"""Affiche « TOP CLUB » du classement virtuel (données fictives)."""

import pytest

PIL = pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from ttvaires import top_club  # noqa: E402


def _joueur(prenom, nom, sexe, virtuels):
    return {"prenom": prenom, "nom": nom, "sexe": sexe, "virtuels": virtuels}


def test_affiche_a4_avec_les_valeurs_du_classement_virtuel(tmp_path):
    joueurs = [_joueur("Paul", "MOREAU", "M", 1420.25), _joueur("Léa", "GIRARD", "F", 911.25), _joueur("Tom", "ROUX", "M", 977),
               _joueur("Inès", "FAURE", "F", 500), _joueur("Hugo", "BLANC", "M", None)]  # sans points virtuels : absent
    joueurs += [_joueur("Noé", f"NOM{i}", "M", 600 - i) for i in range(40)]
    d = {"club": {"nom": "CVTT VAIRES"}, "genere_le": "2026-11-29T10:00", "joueurs": joueurs}
    [(chemin, titre)] = top_club.image_top_club(d, tmp_path)
    assert chemin.name == "top_club.png" and titre == "Top club · classement au 29/11/2026 (affiche à imprimer)"
    assert Image.open(chemin).size == (top_club.L, top_club.H)  # A4 portrait
    # Valeurs : une décimale au plus, arrondi au-dessus à la moitié (comme la FFTT), sans espace des milliers
    assert [top_club.valeur(x) for x in (1420.25, 911.25, 977, 500.0, 528.5)] == ["1420,3", "911,3", "977", "500", "528,5"]
    assert top_club.nom_affiche(joueurs[0]) == "Paul MOREAU"
    assert top_club.image_top_club({"joueurs": [_joueur("A", "B", "M", None)]}, tmp_path) == []


def test_affiche_par_le_chemin_de_la_mise_a_jour(tmp_path):
    from ttvaires import __main__ as m
    d = {"club": {"nom": "CVTT VAIRES"}, "genere_le": "2026-11-29T10:00", "joueurs": [_joueur("Paul", "MOREAU", "M", 1000)]}
    [chemin] = m.faire_images("image_top_club", d, dossier=tmp_path)
    assert m._titres_images[str(chemin)].startswith("Top club · ")
