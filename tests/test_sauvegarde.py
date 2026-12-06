"""Sauvegarde de chaque phase des clubs du 77 (06/12/2026) : « une vraie sauvegarde de la phase 1, même dans 2 ans »."""

import gzip
import json
from datetime import date

from ttvaires import netlify, publier, sauvegarde


class Client:
    """L'API de la FFTT pour une poule : ses informations, ses rencontres, une feuille de match."""

    def get(self, chemin, ttl=None, entetes=None, valide=None, perime_si_erreur=False):
        if "/pools/" in chemin:
            return json.dumps({"@context": "x", "name": "Poule 1", "poolOpponents": []})
        if "/sport_matches?" in chemin:
            return json.dumps({"@context": "x", "hydra:member": [
                {"id": 7, "date": "2026-10-02T00:00:00", "homeOpponent": {"team": {"name": "A 1"}}, "awayOpponent": {"team": {"name": "B 1"}}},
                {"id": 8, "date": "2026-12-18T00:00:00", "homeOpponent": {"team": {"name": "B 1"}}, "awayOpponent": {"team": {"name": "A 1"}}}]})
        return json.dumps({"@context": "x", "id": 7, "homeGamePoints": 30, "awayGamePoints": 12,
                           "homeSheetMatches": [{"player": {"identifier": "1", "points": 900, "person": {"familyName": "EXEMPLE", "givenName": "Jean"}}}]})

    def get_plusieurs(self, chemins, ttl=None, message=None, **options):
        return {c: self.get(c) for c in chemins}

    def oublier(self, chemin):
        pass


def test_sauvegarde_de_la_phase_ecrite_publiee_et_relue(tmp_path):
    page = {"saison": "2026-2027", "phase": 1, "poules": [{"id": 100, "division": "Départementale 1", "niveau": "D1", "feminin": False, "nom": "1"}],
            "clubs": [{"nom": "CLUB A"}]}
    [chemin] = sauvegarde.sauvegarder(Client(), page, tmp_path, date(2026, 12, 6))   # phase 1 commencée il y a plus de 60 jours
    assert chemin.name == "sauvegarde_77_2026-2027-P1.json.gz"
    d = json.loads(gzip.decompress(chemin.read_bytes()))
    [p] = d["poules"]
    assert (d["saison"], d["phase"], p["id"], p["poule"]["name"], len(p["rencontres"])) == ("2026-2027", 1, 100, "Poule 1", 2)
    assert list(p["feuilles"]) == ["7"] and p["feuilles"]["7"]["homeGamePoints"] == 30     # la rencontre à venir n'a pas de feuille
    assert d["page_clubs_du_77"]["clubs"] == [{"nom": "CLUB A"}]
    # Même contenu, même fichier (pas de date dans l'en-tête gzip)
    assert sauvegarde.ecrire(d, tmp_path / "bis").read_bytes() == chemin.read_bytes()
    # Publiée chiffrée sous sauvegardes/, page à télécharger de l'accueil, pas dans l'espace club
    site, etat = tmp_path / "site", {"pages": {}, "images": {}}
    publier.publier_sauvegarde(chemin, "2026-12-06T17:00", site, etat, publier.cle("secret"))
    publie = "sauvegardes/sauvegarde_77_2026-2027-P1.json.gz.chiffre"
    assert etat["pages"][publie]["telechargement"] and "2026-2027 phase 1" in etat["pages"][publie]["titre"]
    assert sauvegarde.lire(site / publie, "secret") == d
    etat = publier.ecrire_etat(site, etat)
    assert publie in etat["fichiers"]                                                        # reprise à chaque mise à jour
    documents = netlify._documents_club(site, etat, tmp_path / "club", "fichiers/", publier.cle("secret"), publier.cle("club"))
    assert documents == []


def test_au_debut_d_une_phase_la_precedente_est_refaite(tmp_path, monkeypatch):
    from ttvaires import departement
    vu = {}
    monkeypatch.setattr(departement, "clubs_du_departement", lambda client, debut: vu.setdefault("debut", debut) and {})
    monkeypatch.setattr(departement, "equipes_et_poules", lambda client, clubs, debut, fin: ({}, {100: {"id": 100, "niveau": "D1"}}))
    page = {"saison": "2026-2027", "phase": 2, "poules": []}
    fichiers = sauvegarde.sauvegarder(Client(), page, tmp_path, date(2027, 1, 20))
    assert [f.name for f in fichiers] == ["sauvegarde_77_2026-2027-P2.json.gz", "sauvegarde_77_2026-2027-P1.json.gz"]
    assert vu["debut"] == "2026-07-01"
    assert len(sauvegarde.sauvegarder(Client(), page, tmp_path / "x", date(2027, 3, 20))) == 1   # plus de 60 jours : figée
