"""Copie du site sur Netlify : accueil public (adversaires), /gg/ chiffré, envoi par l'API Netlify."""

import json
from pathlib import Path

import pytest

from ttvaires import netlify, publier


def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
    except BaseException:  # absente, ou installation cassée
        pytest.skip("bibliothèque cryptography indisponible")


def _site(tmp_path):
    sortie, site = tmp_path / "sortie", tmp_path / "site"
    sortie.mkdir()
    (sortie / "vaires.html").write_text('<!doctype html><html><head><meta charset="utf-8"></head><body>LOGNES 21</body></html>',
                                        encoding="utf-8")
    (sortie / "resultats_vaires.html").write_text("<p>DELOBELLE 780</p>", encoding="utf-8")
    (sortie / "bilan.json").write_text(json.dumps({"debut": "2026-10-20T08:00", "fin": "2026-10-20T08:05", "pages": [
        {"nom": "adversaires", "resume": "ok", "fichiers": ["vaires.html"]},
        {"nom": "résultats", "resume": "ok", "fichiers": ["resultats_vaires.html"]}]}))
    publier.publier(sortie, site, "secret", "ggman23/ggping", "principale")
    return site


def _contenu(page, mot_de_passe):
    import base64
    chiffre = netlify.CHIFFRE.search(page.read_text(encoding="utf-8"))[1]
    return publier.dechiffrer(base64.b64decode(chiffre), publier.cle(mot_de_passe)).decode("utf-8")


def test_accueil_public_et_gg_avec_son_propre_mot_de_passe(tmp_path):
    _crypto()
    site = _site(tmp_path)
    (site / "images").mkdir()
    (site / "images" / "recap_J3.png.chiffre").write_bytes(publier.chiffrer(b"\x89PNG", publier.cle("secret")))
    dossier = netlify.construire(site, tmp_path / "netlify", "secret", "mdp-des-capitaines")
    accueil = (dossier / "index.html").read_text(encoding="utf-8")
    assert "LOGNES 21" in accueil and netlify.NOINDEX in accueil          # adversaires, en clair, non référencé
    page = dossier / "gg" / "resultats.html"
    assert "DELOBELLE" not in page.read_text(encoding="utf-8")            # /gg/ reste chiffré...
    assert _contenu(page, "mdp-des-capitaines") == "<p>DELOBELLE 780</p>"             # ... avec le mot de passe de /gg/
    with pytest.raises(Exception):
        _contenu(page, "secret")                                           # pas avec celui du site GitHub
    image = (dossier / "gg" / "images" / "recap_J3.png.chiffre").read_bytes()
    assert publier.dechiffrer(image, publier.cle("mdp-des-capitaines")) == b"\x89PNG"
    assert (dossier / "gg" / "index.html").read_bytes() == (site / "index.html").read_bytes()
    assert (dossier / "gg" / "etat.json").exists()
    assert (dossier / "robots.txt").read_text().endswith("Disallow: /\n")
    assert "X-Robots-Tag: noindex" in (dossier / "_headers").read_text()
    noms = {f.relative_to(dossier).as_posix() for f in dossier.rglob("*") if f.is_file()}
    assert {"index.html", "gg/resultats.html", "_headers"} <= noms
    # Re-chiffrement stable : refaire la copie ne change pas les fichiers (Netlify ne les renvoie pas)
    avant = page.read_bytes()
    netlify.construire(site, tmp_path / "netlify", "secret", "mdp-des-capitaines")
    assert page.read_bytes() == avant


class _Reponse:
    def __init__(self, statut, contenu=None):
        self.status_code, self._contenu, self.text = statut, contenu or {}, json.dumps(contenu or {})
        self.ok = statut < 400

    def json(self):
        return self._contenu


def test_envoi_par_empreintes_seuls_les_fichiers_changes(monkeypatch, tmp_path):
    import hashlib
    dossier = tmp_path / "netlify"
    (dossier / "club" / "archives").mkdir(parents=True)
    (dossier / "index.html").write_text("nouvelle page")
    (dossier / "club" / "archives" / "J1.chiffre").write_bytes(b"archive")
    envois = []

    def post(url, json=None, headers=None, timeout=None):
        assert url == "https://api.netlify.com/api/v1/sites/ggping.netlify.app/deploys"
        assert headers["Authorization"] == "Bearer jeton"
        assert set(json["files"]) == {"/index.html", "/club/archives/J1.chiffre"}
        # Netlify a déjà l'archive : il ne demande que la nouvelle page
        return _Reponse(200, {"id": "d1", "state": "uploading", "required": [hashlib.sha1(b"nouvelle page").hexdigest()]})

    def put(url, data=None, headers=None, timeout=None):
        envois.append((url, data))
        return _Reponse(200, {})

    monkeypatch.setattr(netlify.requests, "post", post)
    monkeypatch.setattr(netlify.requests, "put", put)
    monkeypatch.setattr(netlify.requests, "get", lambda url, **o: _Reponse(200, {"id": "d1", "state": "ready",
                                                                               "ssl_url": "https://ggping.netlify.app"}))
    monkeypatch.setattr(netlify.time, "sleep", lambda s: None)
    assert netlify.deployer(dossier, "jeton") == "https://ggping.netlify.app"
    assert envois == [("https://api.netlify.com/api/v1/deploys/d1/files/index.html", b"nouvelle page")]

    monkeypatch.setattr(netlify.requests, "post", lambda *a, **o: _Reponse(401))
    with pytest.raises(netlify.ErreurNetlify, match="jeton Netlify refusé"):
        netlify.deployer(dossier, "jeton")
    monkeypatch.setattr(netlify.requests, "post", lambda *a, **o: _Reponse(404))
    with pytest.raises(netlify.ErreurNetlify, match="introuvable"):
        netlify.deployer(dossier, "jeton")


def test_sans_jeton_rien_n_est_envoye(monkeypatch, capsys, tmp_path):
    _crypto()
    monkeypatch.delenv("NETLIFY_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("MOT_DE_PASSE_SITE", "secret")
    monkeypatch.setattr(netlify.requests, "post", lambda *a, **o: pytest.fail("rien ne doit partir sans jeton"))
    monkeypatch.setattr("sys.argv", ["netlify", "--site", str(_site(tmp_path)), "--dossier", str(tmp_path / "copie")])
    netlify.main()
    assert "pas de jeton" in capsys.readouterr().out
    # La copie est quand même prête, avec son empreinte : elle sert à Cloudflare Pages
    assert (tmp_path / "copie" / "index.html").exists() and (tmp_path / "copie" / netlify.SIGNATURE).exists()
    # Site pas encore construit : rien
    monkeypatch.setattr("sys.argv", ["netlify", "--site", str(tmp_path / "absent")])
    netlify.main()
    assert "pas encore construit" in capsys.readouterr().out


def test_garde_fou_mises_en_ligne_du_cycle(monkeypatch):
    from datetime import datetime, timezone
    maintenant = datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc)
    assert netlify.debut_cycle(maintenant) == datetime(2026, 11, 6, tzinfo=timezone.utc)
    assert netlify.debut_cycle(datetime(2026, 1, 3, tzinfo=timezone.utc)) == datetime(2025, 12, 6, tzinfo=timezone.utc)
    deploiements = ([{"created_at": f"2026-11-{j:02d}T07:00:00Z", "state": "ready", "context": "production"} for j in (19, 12, 7)]
                    + [{"created_at": "2026-11-10T07:00:00Z", "state": "error", "context": "production"},
                       {"created_at": "2026-11-05T07:00:00Z", "state": "ready", "context": "production"}])

    class Reponse:
        def raise_for_status(self):
            pass

        def json(self):
            return deploiements

    monkeypatch.setattr(netlify.requests, "get", lambda *a, **o: Reponse())
    # 3 réussies depuis le 6/11 ; l'échec et celle du 5/11 (cycle précédent) ne comptent pas
    assert netlify.envois_du_cycle("jeton", "ggping.netlify.app", maintenant) == 3


def test_espace_club_sur_le_site_github(tmp_path):
    _crypto()
    site = _site(tmp_path)
    dossier = netlify.site_github(site, tmp_path / "github", "secret", "club", "cvtt-vaires", "23cfef06-9803-4df0-b7e7-6631a2490f82")
    assert (dossier / "etat.json").exists() and (dossier / "club" / "index.html").exists()
    page = (dossier / "club" / "index.html").read_text(encoding="utf-8")
    # Le site GitHub est sous /ggping/ : script d'Umami en adresse relative, servi à côté de la page
    assert 'src="stats/umami.js"' in page and (dossier / "club" / "stats" / "umami.js").exists()
    assert page.index('<meta name="cvtt-cle" content="cvtt-vaires-cle-club">') < 1000  # repère de l'appli Android
    assert not (site / "club").exists()  # le site d'origine (source de la copie Netlify) n'est pas touché


def test_sans_mot_de_passe_gg_seul_l_accueil_est_publie(tmp_path):
    _crypto()
    dossier = netlify.construire(_site(tmp_path), tmp_path / "netlify", "secret", "")
    assert (dossier / "index.html").exists() and not (dossier / "gg").exists()


def test_espace_club_avec_son_propre_mot_de_passe(tmp_path):
    _crypto()
    site = _site(tmp_path)
    (site / "images").mkdir()
    (site / "images" / "recap_J3.png.chiffre").write_bytes(publier.chiffrer(b"\x89PNG", publier.cle("secret")))
    etat = json.loads((site / "etat.json").read_text(encoding="utf-8"))
    etat["images"]["images/recap_J3.png.chiffre"] = {"titre": "Récapitulatif J3", "groupe": "rencontres", "ordre": 0,
                                                     "date": "2026-10-20T08:05", "nom_telecharge": "recap_J3.png"}
    (site / "etat.json").write_text(json.dumps(etat), encoding="utf-8")
    dossier = netlify.construire(site, tmp_path / "netlify", "secret", "", "mdp-du-club")
    club = dossier / "club"
    cle = publier.cle("mdp-du-club")
    lire = lambda nom: publier.dechiffrer((club / "fichiers" / f"{nom}.chiffre").read_bytes(), cle)  # noqa: E731
    assert lire("resultats_vaires.html") == b"<p>DELOBELLE 780</p>"   # pages sous leur nom d'origine
    assert lire("vaires.html").startswith(b"<!doctype html>") and lire("recap_J3.png") == b"\x89PNG"
    assert lire("verif") == netlify.VERIF_CLUB
    with pytest.raises(Exception):
        publier.dechiffrer((club / "fichiers" / "vaires.html.chiffre").read_bytes(), publier.cle("secret"))
    page = (club / "index.html").read_text(encoding="utf-8")
    assert "DELOBELLE" not in page and "LOGNES" not in page            # la liste ne contient aucun nom de joueur
    donnees = json.loads(page.split('<script id="donnees" type="application/json">')[1].split("</script>")[0])
    assert [(d["fichier"], d["type"]) for d in donnees["documents"]] == [
        ("vaires.html", "page"), ("resultats_vaires.html", "page"), ("recap_J3.png", "image")]
    assert "dispatches" not in page and "jeton" not in page.lower()     # pas de lancement de mise à jour
    assert not (dossier / "gg").exists()                               # pas de secret pour /gg/ : non publié


def test_espace_club_avec_les_archives(tmp_path):
    _crypto()
    from ttvaires import archives
    site = _site(tmp_path)
    # une archive : un petit site complet sous archives/<clé>/
    sortie_j1 = tmp_path / "sortie_j1"
    sortie_j1.mkdir()
    (sortie_j1 / "resultats_vaires.html").write_text("<p>J1 : DELOBELLE 780</p>", encoding="utf-8")
    (sortie_j1 / "bilan.json").write_text(json.dumps({"debut": "2026-10-01T08:00", "fin": "2026-10-01T08:05", "pages": [
        {"nom": "résultats", "resume": "ok", "fichiers": ["resultats_vaires.html"]}]}))
    infos = {"titre": "Journée 1", "journee": 1, "phase": 1, "saison": "2026-2027", "date_reference": "2026-10-01"}
    publier.publier(sortie_j1, site / "archives" / "2026-2027-P1-J1", "secret", archive={**infos, "retour": "../../"})
    etat = json.loads((site / "etat.json").read_text(encoding="utf-8"))
    etat["archives"] = {"2026-2027-P1-J1": {**infos, "dossier": "archives/2026-2027-P1-J1/",
                        "fichiers": [f"archives/2026-2027-P1-J1/{f.relative_to(site / 'archives' / '2026-2027-P1-J1').as_posix()}"
                                     for f in (site / "archives" / "2026-2027-P1-J1").rglob("*") if f.is_file()]}}
    etat = publier.ecrire_etat(site, etat)
    assert "archives/2026-2027-P1-J1/resultats.html" in etat["fichiers"]   # repris à chaque mise à jour
    dossier = netlify.construire(site, tmp_path / "netlify", "secret", "", "mdp-du-club")
    page = (dossier / "club" / "index.html").read_text(encoding="utf-8")
    donnees = json.loads(page.split('<script id="donnees" type="application/json">')[1].split("</script>")[0])
    [archive] = donnees["archives"]
    assert archive["titre"] == "Journée 1" and archive["date_reference"] == "2026-10-01"
    [doc] = archive["documents"]
    assert doc["chemin"] == "archives/2026-2027-P1-J1/fichiers/resultats_vaires.html.chiffre"
    assert publier.dechiffrer((dossier / "club" / doc["chemin"]).read_bytes(), publier.cle("mdp-du-club")) == "<p>J1 : DELOBELLE 780</p>".encode()
    assert "DELOBELLE" not in page


def test_journees_a_archiver():
    from datetime import date
    from ttvaires.archives import a_archiver
    journees = [(1, "2026-09-25"), (2, "2026-10-02"), (3, "2026-10-16"), (4, "2026-11-06")]
    assert a_archiver(journees, date(2026, 10, 20)) == [(1, date(2026, 10, 1)), (2, date(2026, 10, 15))]
    # la J4 a commencé : la J3 passe en archive, datée de la veille de la J4
    assert a_archiver(journees, date(2026, 11, 6))[-1] == (3, date(2026, 11, 5))
    assert a_archiver(journees, date(2026, 9, 1)) == []
    # 15/12/2026 : la dernière journée de la phase (pas de suivante) est archivée 3 jours après son début
    phase = journees + [(5, "2026-11-20"), (6, "2026-11-27"), (7, "2026-12-11")]
    assert a_archiver(phase, date(2026, 12, 13))[-1] == (6, date(2026, 12, 10))
    assert a_archiver(phase, date(2026, 12, 14))[-1] == (7, date(2026, 12, 14))
    assert len(a_archiver(phase, date(2026, 12, 20))) == 7


def test_archive_refaite_si_presentation_surnoms_photo_ou_logos_changent(tmp_path, monkeypatch):
    from ttvaires.archives import signature
    monkeypatch.delenv("SURNOMS", raising=False)
    imports = tmp_path / "import"
    imports.mkdir()
    avant = signature("secret", 2, imports)
    assert signature("secret", 2, imports) == avant
    (imports / "photo_J3.jpg").write_bytes(b"photo d'une autre journee")
    assert signature("secret", 2, imports) == avant
    monkeypatch.setenv("SURNOMS", "GUITTON Marc = Marc G")
    avec_surnom = signature("secret", 2, imports)
    assert avec_surnom != avant and "Marc" not in avec_surnom
    (imports / "photo_J2.jpg").write_bytes(b"photo de la J2")
    assert signature("secret", 2, imports) != avec_surnom
    assert signature("autre mot de passe", 2, imports) != signature("secret", 2, imports)
    actuelle = signature("secret", 2, imports)
    monkeypatch.setattr("ttvaires.archives.FORMAT", 99)  # nouvelle présentation : archives refaites une fois
    assert signature("secret", 2, imports) != actuelle


def test_compteur_de_visites_seulement_s_il_est_regle(tmp_path):
    _crypto()
    site = _site(tmp_path)
    sans = netlify.construire(site, tmp_path / "sans", "secret", "mdp-gg", "mdp-club")
    assert not [f for f in sans.rglob("*.html") if "goatcounter.com" in f.read_text(encoding="utf-8")]
    avec = netlify.construire(site, tmp_path / "avec", "secret", "mdp-gg", "mdp-club", "cvtt-vaires")
    accueil = (avec / "index.html").read_text(encoding="utf-8")
    assert 'data-goatcounter="https://cvtt-vaires.goatcounter.com/count"' in accueil
    assert f'integrity="{netlify.GOATCOUNTER_SRI}"' in accueil and "no_onload" not in accueil  # une vue par chargement
    assert "compteurVisiteurs()" in accueil and "appareils/" in accueil  # appareils différents, sans identifiant
    for page in (avec / "club" / "index.html", avec / "gg" / "index.html"):
        texte = page.read_text(encoding="utf-8")
        assert '"no_onload": true' in texte and "window.compteur(chemin" in texte  # la page compte elle-même
    assert "goatcounter.com" not in (avec / "gg" / "resultats.html").read_text(encoding="utf-8")
    assert not (avec / "stats").exists() and "data-website-id" not in accueil
    # Umami en plus : script servi par le site (copie figée), pages vues comptées par la page dans /club/
    uuid = "23cfef06-9803-4df0-b7e7-6631a2490f82"
    deux = netlify.construire(site, tmp_path / "deux", "secret", "mdp-gg", "mdp-club", "cvtt-vaires", uuid)
    assert (deux / "stats" / "umami.js").read_bytes() == netlify.UMAMI_JS.read_bytes()
    accueil, club = ((deux / f).read_text(encoding="utf-8") for f in ("index.html", "club/index.html"))
    assert f'src="/stats/umami.js" data-website-id="{uuid}" data-performance="true"' in accueil
    assert f'data-website-id="{uuid}" data-auto-track="false"' in club and 'const ACTIFS = ["goatcounter", "umami"]' in club
    assert 'data-host-url="https://cloud.umami.is"' in club  # envoi direct, pas par le relais
    assert 'data-before-send="umamiAvantEnvoi"' in club and "navigator.webdriver ||" in club  # robots écartés
    assert 'data-exclude-hash="true"' in accueil
    seul = netlify.construire(site, tmp_path / "seul", "secret", "", "mdp-club", "", uuid)
    club = (seul / "club" / "index.html").read_text(encoding="utf-8")
    assert 'const ACTIFS = ["umami"]' in club and "goatcounter.com" not in club
    assert netlify.code_umami(f'<script defer src="https://cloud.umami.is/script.js" data-website-id="{uuid}"></script>') == uuid
    assert netlify.code_umami("ggman23") == ""
    # Seul le code du compte est accepté (pas une autre adresse)
    assert netlify.code_goatcounter("https://CVTT-Vaires.goatcounter.com/count") == "cvtt-vaires"
    assert netlify.code_goatcounter("https://exemple.com/x") == "" and netlify.code_goatcounter("") == ""


def test_copie_identique_pas_renvoyee(tmp_path, monkeypatch):
    """15 crédits Netlify par envoi : une mise à jour sans rien de nouveau (seule la date de
    génération change) ne renvoie pas la copie ; un résultat nouveau, si."""
    _crypto()
    monkeypatch.delenv("SURNOMS", raising=False)

    def site_avec(resultat, genere_le, dossier):
        sortie, site = tmp_path / f"sortie_{dossier}", tmp_path / dossier
        sortie.mkdir()
        (sortie / "resultats_vaires.html").write_text(
            f'<script id="donnees">{{"genere_le": "{genere_le}", "score": "{resultat}"}}</script>', encoding="utf-8")
        (sortie / "bilan.json").write_text(json.dumps({"debut": genere_le, "fin": genere_le, "pages": [
            {"nom": "résultats", "resume": "ok", "fichiers": ["resultats_vaires.html"]}]}))
        publier.publier(sortie, site, "secret")
        return netlify.signature_contenu(site, "secret", ("mdp-gg", "mdp-club", "", ""))

    lundi = site_avec("19-23", "2026-10-19T08:07", "lundi")
    assert site_avec("19-23", "2026-10-20T08:07", "mardi") == lundi                 # seule la date change
    assert site_avec("20-22", "2026-10-20T08:07", "corrige") != lundi              # un résultat change
    site = tmp_path / "lundi"
    assert netlify.signature_contenu(site, "secret", ("autre-mdp-gg", "mdp-club", "", "")) != lundi  # réglage changé
    assert "19-23" not in lundi and len(lundi) == 64                               # publiée sans rien révéler

    envois = []
    monkeypatch.setattr(netlify, "deployer", lambda dossier, jeton, nom: envois.append(dossier) or "https://ggping.netlify.app")
    monkeypatch.setattr("sys.argv", ["netlify", "--site", str(site), "--dossier", str(tmp_path / "netlify")])
    for nom, valeur in {"NETLIFY_AUTH_TOKEN": "jeton", "MOT_DE_PASSE_SITE": "secret", "MOT_DE_PASSE_GG": "mdp-gg",
                        "MOT_DE_PASSE_CLUB": "mdp-club"}.items():
        monkeypatch.setenv(nom, valeur)
    for nom in ("GOATCOUNTER", "UMAMI", "FORCER_NETLIFY", "NETLIFY_SITE"):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setattr(netlify, "signature_en_ligne", lambda nom: lundi)
    netlify.main()
    assert envois == []                                                            # identique : rien n'est envoyé
    monkeypatch.setenv("FORCER_NETLIFY", "true")
    netlify.main()
    assert len(envois) == 1 and (envois[0] / netlify.SIGNATURE).read_text().strip() == lundi
    monkeypatch.delenv("FORCER_NETLIFY")
    monkeypatch.setattr(netlify, "signature_en_ligne", lambda nom: None)           # copie en ligne illisible
    netlify.main()
    assert len(envois) == 2


def test_netlify_seulement_si_demande(monkeypatch, capsys, tmp_path):
    _crypto()
    monkeypatch.setenv("NETLIFY_AUTH_TOKEN", "jeton")
    monkeypatch.setenv("NETLIFY_ENVOI", "false")
    monkeypatch.setenv("MOT_DE_PASSE_SITE", "secret")
    monkeypatch.setattr(netlify.requests, "post", lambda *a, **o: pytest.fail("Netlify n'est pas demandé"))
    monkeypatch.setattr(netlify, "signature_en_ligne", lambda site: pytest.fail("rien à comparer"))
    monkeypatch.setattr("sys.argv", ["netlify", "--site", str(_site(tmp_path)), "--dossier", str(tmp_path / "copie")])
    netlify.main()
    assert "pas demandé" in capsys.readouterr().out
    assert (tmp_path / "copie" / netlify.SIGNATURE).exists()  # la copie sert quand même à Cloudflare


def test_actions_des_pages_envoyees_aux_compteurs():
    """Événements des pages /77/, /cal/... (« 77/onglet/joueurs ») : pour Umami, nommés par l'action, le
    détail rangé sous son nom ; ceux de l'espace club gardent « fichier ». Exécuté avec Node s'il est là."""
    import shutil
    import subprocess
    node = shutil.which("node")
    html = netlify.avec_compteurs("<head></head>", "", "uuid-essai")
    script = html.split("<script>\n", 1)[1].split("\n</script>", 1)[0]
    assert "__ACTIONS_PAGES__" not in script and '"onglet"' in script
    if not node:
        return
    essai = """
const envois = [];
global.window = { umami: { track: (...a) => envois.push(a) } };
global.navigator = {}; global.location = { hash: "" }; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
global.alert = () => {};
""" + script + """
window.compteurPret("umami");
window.compteur("77/onglet/joueurs", "Clubs du 77 · onglet Joueurs", true);
window.compteur("cal/mois/2026-12", "Calendrier · mois", true);
window.compteur("club/telechargement/resultats_vaires.xlsx", "Téléchargement", true);
console.log(JSON.stringify(envois));
"""
    sortie = json.loads(subprocess.run([node, "-e", essai], capture_output=True, text=True, check=True).stdout)
    assert sortie == [["onglet", {"espace": "77", "onglet": "joueurs"}], ["mois", {"espace": "cal", "mois": "2026-12"}],
                      ["telechargement", {"espace": "club", "fichier": "resultats_vaires.xlsx"}]]


def test_page_club_et_v2_restees_ouvertes_se_rechargent_apres_une_mise_a_jour(tmp_path):
    """05/12/2026 : une page /club/ restée ouverte depuis la nuit montrait la feuille de match d'une équipe saisie entre
    deux mises à jour (relue en ligne) mais pas son image (liste gardée dans la page). maj.json (en clair, la date de la
    mise à jour) permet à la page, et à la v2, de se recharger quand une mise à jour plus récente est en ligne."""
    _crypto()
    dossier = netlify.construire(_site(tmp_path), tmp_path / "netlify", "secret", "", "mdp-du-club")
    page = (dossier / "club" / "index.html").read_text(encoding="utf-8")
    donnees = json.loads(page.split('<script id="donnees" type="application/json">')[1].split("</script>")[0])
    assert json.loads((dossier / "club" / "maj.json").read_text(encoding="utf-8")) == {"maj": donnees["maj"]} and donnees["maj"]
    for texte in ("async function verifierMaj(recharger)", "maj.json?t=", '"visibilitychange"', "location.reload()",
                  "Mise à jour plus récente en ligne"):
        assert texte in page, texte
    if (dossier / "v2").exists():
        assert json.loads((dossier / "v2" / "maj.json").read_text(encoding="utf-8")) == {"maj": donnees["maj"]}
    commun = (Path(__file__).resolve().parent.parent / "ttvaires" / "v2" / "commun.js").read_text(encoding="utf-8")
    assert "async function verifierMaj(recharger)" in commun and "${RACINE}maj.json?t=" in commun
