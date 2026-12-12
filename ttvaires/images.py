"""Images PNG des tableaux, lisibles sur un téléphone (à partager dans les groupes du club).

Les images sont dessinées avec Pillow et une police fournie avec l'outil (Liberation Sans,
dossier polices/) : le PC et la mise à jour en ligne produisent les mêmes images.
- largeur 1080 points (pleine largeur d'un téléphone), dessinées en double résolution puis
  réduites : texte et pictogrammes lissés ;
- 25 lignes au plus par image : une image très haute serait réduite (illisible) par les
  messageries ; un long tableau donne plusieurs images numérotées (1/3, 2/3...), plus une
  version en une seule image verticale (..._complet.png) pour qui préfère faire défiler.

Une fonction par page : images_virtuel, images_resultats, images_rencontres, images_effectif,
images_adversaires.
Chacune écrit ses images dans le dossier donné et renvoie [(chemin, titre)].
"""

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .placements import resume_joueur

POLICES = Path(__file__).with_name("polices")
LARGEUR = 1080          # largeur de l'image (points)
S = 2                   # facteur de suréchantillonnage du dessin
MARGE = 18
LIGNES_PAR_IMAGE = 25
TAILLE = 26             # texte des cellules
TAILLE_PETIT = 18       # texte secondaire
TAILLE_ENTETE = 19
HAUTEUR_LIGNE, HAUTEUR_LIGNE_DOUBLE = 50, 68
NOM_MIN = 230           # largeur minimale de la colonne du nom (l'image s'élargit au besoin)
RENC_PL = 80            # colonne « Renc. » du tableau des placements (fiche d'un adversaire)
FICHE_MIN = 720         # largeur minimale d'une image ajustée à son contenu (fiche d'un adversaire)
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]

# Couleurs (celles des pages HTML)
BLANC, NOIR = "#ffffff", "#1c2330"
DOUX = "#5b6576"
BORD = "#d5d9df"
ZEBRE = "#f5f6f8"
TITRE_FOND, TITRE_TEXTE, TITRE_DOUX = "#173b60", "#ffffff", "#c9d6e6"
ENTETE = "#f8cbad"
SECTION = "#e7effb"
POS_FOND, POS_TEXTE = "#c6efce", "#006100"
NEG_FOND, NEG_TEXTE = "#ffc7ce", "#9c0006"
V_TOUT, V_PLUS, V_MOINS, V_ZERO = "#00b050", "#92d050", "#ffff00", "#ff0000"
OK_FOND, OK_TEXTE = "#e3f4ea", "#1d7a46"
DOM_FOND, DOM_TEXTE = "#e3f4ea", "#1d7a46"
EXT_FOND, EXT_TEXTE = "#fbeedd", "#a45a00"
PUCE_FOND, FILLE_FOND, FILLE_TEXTE = "#eef0f3", "#fde4ef", "#b0306a"
ATT_TEXTE = "#a45a00"   # alerte (joueur bientôt brûlé)

_polices = {}


def police(taille, gras=False):
    cle = (round(taille * S), gras)
    if cle not in _polices:
        nom = "LiberationSans-Bold.ttf" if gras else "LiberationSans-Regular.ttf"
        _polices[cle] = ImageFont.truetype(str(POLICES / nom), cle[0])
    return _polices[cle]


def largeur_texte(texte, taille, gras=False):
    return police(taille, gras).getlength(texte) / S


# ---------------------------------------------------------------------------
# Cellules et éléments
# ---------------------------------------------------------------------------

class C:
    """Une cellule : texte principal, couleurs, texte secondaire (sous ou après), pictogramme, puces."""

    def __init__(self, texte="", fond=None, couleur=None, gras=False, sous=None, apres=None, icone=None,
                 puces=None, alternatives=(), align=None, taille_puces=18):
        self.texte, self.fond, self.couleur, self.gras = str(texte if texte is not None else ""), fond, couleur, gras
        self.sous, self.apres, self.icone, self.puces = sous, apres, icone, puces or []
        self.alternatives, self.align, self.taille_puces = alternatives, align, taille_puces


class Col:
    def __init__(self, titre, largeur=None, align="c"):
        self.titre, self.largeur, self.align = titre, largeur, align


def colonnes_egales(colonnes, largeur_totale):
    """Répartit la largeur : les colonnes sans largeur (le nom du joueur) prennent le reste, au moins
    NOM_MIN (l'image est alors plus large : voir largeur_image)."""
    fixes = sum(c.largeur for c in colonnes if c.largeur)
    libres = [c for c in colonnes if not c.largeur]
    reste = max(NOM_MIN * len(libres), largeur_totale - fixes)
    for c in libres:
        c.largeur = reste / len(libres)
    return colonnes


def largeur_image(colonnes):
    return max(LARGEUR, round(sum(c.largeur for c in colonnes) + 2 * MARGE))


def largeur_naturelle(cel):
    """Largeur (points) qu'il faut à une cellule pour s'afficher sans être réduite (voir _cellule)."""
    if cel.icone in ("ok", "flamme"):
        return 40
    if cel.puces:
        return (sum(max(round(cel.taille_puces * 1.9), largeur_texte(t, cel.taille_puces, True) + 14) for t, _, _ in cel.puces)
                + 4 * (len(cel.puces) - 1) + 8)
    largeur = largeur_texte(cel.texte, TAILLE, cel.gras) + 14 + (16 if cel.icone else 0)
    if cel.apres:
        largeur += largeur_texte(f" {cel.apres}", TAILLE_PETIT - 1)
    if cel.sous:
        largeur = max(largeur, largeur_texte(cel.sous, TAILLE_PETIT) + 16)
    return largeur


class Rendu:
    """Construit une image : bandeau de titre, sections, tableaux, notes. Mesure puis dessine."""

    def __init__(self, largeur=LARGEUR):
        self.largeur = largeur
        self.elements = []  # (hauteur, fonction de dessin(draw, img, y))

    # -- éléments -------------------------------------------------------
    def titre(self, texte, sous_titre=None):
        lignes = lignes_sous_titre(sous_titre, self.largeur - 2 * MARGE) if sous_titre else []
        h = 64 + (30 + 25 * (len(lignes) - 1) if lignes else 0)

        def dessiner(d, img, y):
            d.rectangle([0, y * S, self.largeur * S, (y + h) * S], fill=TITRE_FOND)
            t, taille = ajuster(texte, self.largeur - 2 * MARGE, 32, True)
            d.text((MARGE * S, (y + 16) * S), t, font=police(taille, True), fill=TITRE_TEXTE)
            for i, ligne in enumerate(lignes):
                t, taille = ajuster(ligne, self.largeur - 2 * MARGE, 19)
                d.text((MARGE * S, (y + 58 + 25 * i) * S), t, font=police(taille), fill=TITRE_DOUX)
        self.elements.append((h, dessiner))

    def section(self, texte, detail=None):
        h = 44

        def dessiner(d, img, y):
            d.rectangle([0, (y + 6) * S, self.largeur * S, (y + h) * S], fill=SECTION)
            d.text((MARGE * S, (y + 14) * S), texte, font=police(22, True), fill=NOIR)
            if detail:
                x = MARGE + largeur_texte(texte, 22, True) + 12
                t, taille = ajuster(detail, self.largeur - x - MARGE, 17)
                d.text((x * S, (y + 18) * S), t, font=police(taille), fill=DOUX)
        self.elements.append((h, dessiner))

    def texte(self, texte, taille=17, couleur=DOUX, gras=False):
        lignes = couper(texte, self.largeur - 2 * MARGE, taille, gras)
        h = 10 + len(lignes) * (taille + 6)

        def dessiner(d, img, y):
            for i, l in enumerate(lignes):
                d.text((MARGE * S, (y + 6 + i * (taille + 6)) * S), l, font=police(taille, gras), fill=couleur)
        self.elements.append((h, dessiner))

    def espace(self, h=8):
        self.elements.append((h, lambda d, img, y: None))

    def entete(self, colonnes):
        nb = max(len(c.titre.split("\n")) for c in colonnes)
        h = 14 + nb * 23

        def dessiner(d, img, y):
            x = MARGE
            d.rectangle([MARGE * S, y * S, (self.largeur - MARGE) * S, (y + h) * S], fill=ENTETE)
            for c in colonnes:
                lignes = c.titre.split("\n")
                y0 = y + (h - len(lignes) * 23) / 2
                for i, l in enumerate(lignes):
                    t, taille = ajuster(l, c.largeur - 6, TAILLE_ENTETE, True)
                    _texte_aligne(d, t, taille, True, x, c.largeur, y0 + i * 23, c.align, NOIR)
                x += c.largeur
        self.elements.append((h, dessiner))

    def ligne(self, colonnes, cellules, zebre=False):
        h = HAUTEUR_LIGNE_DOUBLE if any(c.sous for c in cellules) else HAUTEUR_LIGNE

        def dessiner(d, img, y):
            x = MARGE
            if zebre:
                d.rectangle([MARGE * S, (y * S) + S, (self.largeur - MARGE) * S, (y + h) * S], fill=ZEBRE)
            for col, cel in zip(colonnes, cellules):
                _cellule(d, img, cel, col, x, y, h)
                x += col.largeur
            d.line([MARGE * S, (y + h) * S, (self.largeur - MARGE) * S, (y + h) * S], fill=BORD, width=S)
        self.elements.append((h, dessiner))

    def tableau(self, colonnes, lignes):
        self.entete(colonnes)
        for i, cellules in enumerate(lignes):
            self.ligne(colonnes, cellules, zebre=i % 2 == 1)

    def pied(self, texte):
        self.espace(6)
        self.texte(texte, 15)

    # -- image ------------------------------------------------------------
    def image(self):
        hauteur = sum(h for h, _ in self.elements) + 12
        img = Image.new("RGB", (round(self.largeur * S), round(hauteur * S)), BLANC)
        d = ImageDraw.Draw(img)
        y = 0
        for h, dessiner in self.elements:
            dessiner(d, img, y)
            y += h
        return img.resize((round(self.largeur), round(hauteur)), Image.LANCZOS)


# ---------------------------------------------------------------------------
# Texte : ajustement, coupure, alignement
# ---------------------------------------------------------------------------

_INITIALE = re.compile(r"^(.*\S)( \w\.)$")


def couper_un_peu(texte):
    """Un caractère de moins, avec « … » ; l'initiale du prénom d'un « NOM P. » reste (« DELACROIX DOM… A. »)."""
    m = _INITIALE.match(texte)
    if m and len(m[1]) > 2:
        base = m[1].rstrip("…")
        return base[:-1].rstrip() + "…" + m[2]
    return texte[:-2] + "…"


def ajuster(texte, largeur, taille, gras=False, alternatives=(), taille_min=None):
    """Texte qui tient dans la largeur : alternatives plus courtes, puis police réduite, puis « … »."""
    taille_min = taille_min or taille * 0.78
    for t in (texte, *alternatives):
        if largeur_texte(t, taille, gras) <= largeur:
            return t, taille
    t = alternatives[-1] if alternatives else texte
    tl = taille
    while tl > taille_min and largeur_texte(t, tl, gras) > largeur:
        tl -= 0.5
    while len(t) > 1 and largeur_texte(t, tl, gras) > largeur:
        t = couper_un_peu(t)
    return t, tl


def couper(texte, largeur, taille, gras=False):
    mots, lignes, courante = texte.split(), [], ""
    for m in mots:
        essai = (courante + " " + m).strip()
        if largeur_texte(essai, taille, gras) <= largeur or not courante:
            courante = essai
        else:
            lignes.append(courante)
            courante = m
    if courante:
        lignes.append(courante)
    return lignes or [""]


def lignes_sous_titre(texte, largeur, taille=19, maxi=3):
    """Sous-titre sur une ligne s'il tient, sinon coupé aux « · » (puis entre les mots) : 3 lignes au plus."""
    if largeur_texte(texte, taille) <= largeur:
        return [texte]
    lignes = []
    for morceau in texte.split(" · "):
        if lignes and largeur_texte(f"{lignes[-1]} · {morceau}", taille) <= largeur:
            lignes[-1] += f" · {morceau}"
        else:
            lignes += couper(morceau, largeur, taille)
    return lignes if len(lignes) <= maxi else lignes[:maxi - 1] + [" ".join(lignes[maxi - 1:])]


def _texte_aligne(d, texte, taille, gras, x, largeur, y, align, couleur):
    lt = largeur_texte(texte, taille, gras)
    if align == "g":
        x0 = x + 8
    elif align == "d":
        x0 = x + largeur - 8 - lt
    else:
        x0 = x + (largeur - lt) / 2
    d.text((x0 * S, y * S), texte, font=police(taille, gras), fill=couleur)
    return x0, lt


def _avec_suffixe(cel, place, taille):
    """(texte, taille) du nom qui laisse la place du suffixe, ou None."""
    for t in (cel.texte, *cel.alternatives):
        if largeur_texte(t, taille, cel.gras) <= place:
            return t, taille
    t, tl = (cel.alternatives or [cel.texte])[-1], taille
    while tl > taille * 0.72 and largeur_texte(t, tl, cel.gras) > place:
        tl -= 0.5
    while len(t) > 6 and largeur_texte(t, tl, cel.gras) > place:  # nom très long : « DELACROIX DOM… A. » plutôt que sans catégorie
        t = couper_un_peu(t)
    return (t, tl) if largeur_texte(t, tl, cel.gras) <= place else None


def _cellule(d, img, cel, col, x, y, h):
    if cel.fond:
        d.rectangle([(x + 1) * S, (y + 1) * S, (x + col.largeur - 1) * S, (y + h - 1) * S], fill=cel.fond)
    align = cel.align or col.align
    if cel.icone in ("ok", "flamme"):
        _icone(img, cel.icone, x + col.largeur / 2, y + h / 2, 30)
        return
    if cel.puces:
        _puces(d, cel.puces, x, col.largeur, y + h / 2, cel.taille_puces)
        return
    taille, tp = TAILLE, TAILLE_PETIT - 1
    dispo = col.largeur - 14 - (16 if cel.icone else 0)
    suffixe = f" {cel.apres}" if cel.apres else ""
    t, tl = ajuster(cel.texte, dispo, taille, cel.gras, cel.alternatives)
    if suffixe and largeur_texte(t, tl, cel.gras) + largeur_texte(suffixe, tp) > dispo:
        # 28/11 : la catégorie (ou ce qui suit le nom) reste ; le nom se raccourcit d'abord (« GRIFFE K. », « GRIFFE »),
        # puis sa police (jusqu'à 78 %) ; le suffixe ne saute que si rien de cela ne suffit
        t, tl = _avec_suffixe(cel, dispo - largeur_texte(suffixe, tp), taille) or (t, tl)
        if largeur_texte(t, tl, cel.gras) + largeur_texte(suffixe, tp) > dispo:
            suffixe = ""
    ty = y + 7 if cel.sous else y + (h - tl * 1.15) / 2
    lt_total = largeur_texte(t, tl, cel.gras) + (largeur_texte(suffixe, tp) if suffixe else 0) + (16 if cel.icone else 0)
    if align == "g":
        x0 = x + 8
    elif align == "d":
        x0 = x + col.largeur - 8 - lt_total
    else:
        x0 = x + (col.largeur - lt_total) / 2
    d.text((x0 * S, ty * S), t, font=police(tl, cel.gras), fill=cel.couleur or NOIR)
    xs = x0 + largeur_texte(t, tl, cel.gras)
    if suffixe:
        d.text((xs * S, (ty + tl - tp - 1) * S), suffixe, font=police(tp), fill=DOUX)
        xs += largeur_texte(suffixe, tp)
    if cel.icone in ("monte", "descend"):
        _triangle(d, xs + 9, ty + tl * 0.55, cel.icone)
    if cel.sous:
        s, ts = ajuster(cel.sous, col.largeur - 16, TAILLE_PETIT)
        _texte_aligne(d, s, ts, False, x, col.largeur, y + 40, align, DOUX)


def _puces(d, puces, x, largeur, cy, taille=18):
    """Petites étiquettes arrondies (numéros d'équipes jouées, DOM/EXT, scores des manches...)."""
    tailles = [max(round(taille * 1.9), largeur_texte(t, taille, True) + 14) for t, _, _ in puces]
    total = sum(tailles) + 4 * (len(puces) - 1)
    x0 = x + (largeur - total) / 2
    demi = taille * 0.83
    for (texte, fond, couleur), w in zip(puces, tailles):
        d.rounded_rectangle([x0 * S, (cy - demi) * S, (x0 + w) * S, (cy + demi) * S], radius=7 * S, fill=fond)
        _texte_aligne(d, texte, taille, True, x0, w, cy - taille * 0.583, "c", couleur)
        x0 += w + 4


def _triangle(d, cx, cy, sens):
    t = 7
    pts = [(cx - t, cy + t * 0.6), (cx + t, cy + t * 0.6), (cx, cy - t)] if sens == "monte" \
        else [(cx - t, cy - t * 0.6), (cx + t, cy - t * 0.6), (cx, cy + t)]
    d.polygon([(px * S, py * S) for px, py in pts], fill=POS_TEXTE if sens == "monte" else NEG_TEXTE)


_icones = {}


def _icone(img, nom, cx, cy, taille):
    """Pictogramme dessiné à 4 fois sa taille puis réduit (bords lisses) : coche verte ou flamme."""
    cle = (nom, taille)
    if cle not in _icones:
        n = round(taille * S * 4)
        ic = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(ic)
        if nom == "ok":
            d.rounded_rectangle([n * .06, n * .06, n * .94, n * .94], radius=n * .25, fill=OK_FOND)
            d.line([(n * .26, n * .52), (n * .43, n * .69), (n * .75, n * .33)], fill=OK_TEXTE,
                   width=round(n * .11), joint="curve")
        else:
            _flamme(d, n)
        _icones[cle] = ic.resize((round(taille * S), round(taille * S)), Image.LANCZOS)
    ic = _icones[cle]
    img.paste(ic, (round((cx - taille / 2) * S), round((cy - taille / 2) * S)), ic)


def _flamme(d, n):
    """Flamme : goutte pointue en haut et arrondie en bas (courbe paramétrique), cœur jaune."""
    def forme(echelle, couleur):
        pts = []
        for i in range(97):
            t = 2 * math.pi * i / 96
            x = 0.36 * math.sin(t) * abs(math.sin(t / 2)) ** 1.25
            y = -0.45 * math.cos(t)
            x += 0.08 * max(0.0, math.cos(t)) ** 2  # pointe penchée
            # mise à l'échelle autour du bas de la flamme
            pts.append(((0.5 + x * echelle) * n, (0.95 - (0.45 - y) * echelle) * n))
        d.polygon(pts, fill=couleur)
    forme(1.0, "#e8590c")
    forme(0.55, "#ffb703")


# ---------------------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------------------

def fmt(x, dec=None):
    """Nombre à la française. Arrondi « au-dessus » à la moitié, comme la FFTT et les pages (911,25 donne 911,3) :
    le format de Python arrondit au pair (911,2), d'où l'écart signalé le 28/11 entre l'image et la page."""
    if x is None:
        return ""
    if dec is None:
        dec = 0 if float(x).is_integer() else (1 if float(x * 2).is_integer() else 2)
    arrondi = Decimal(str(x)).quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)
    return f"{arrondi:,.{dec}f}".replace(",", " ").replace(".", ",")


def signe(x, dec=None):
    return "" if x is None else ("+" if x > 0 else "") + fmt(x, dec)


def jour_fr(iso):
    d = date.fromisoformat(iso[:10])
    return f"{JOURS[d.weekday()]} {d:%d/%m}"


def nom_alternatives(nom, prenom):
    """(« NOM Prénom », formes plus courtes). L'initiale du prénom reste toujours (« DURAND C. », demande du 28/11 :
    deux frères ont le même nom) : jamais le nom seul ; s'il le faut, le nom est coupé (« DELACROIX DOM… A. »)."""
    nom, prenom = (nom or "").strip(), (prenom or "").strip()
    complet = f"{nom} {prenom}".strip()
    return complet, [f"{nom} {prenom[0]}."] if prenom else [nom]


def cel_nom(nom, prenom, apres=None, gras=False):
    complet, alt = nom_alternatives(nom, prenom)
    return C(complet, align="g", alternatives=alt, apres=apres, gras=gras)


def cel_points(x, fond=False, dec=None):
    if x is None:
        return C("")
    if fond:
        return C(signe(x, dec), fond=POS_FOND if x > 0 else NEG_FOND if x < 0 else None,
                 couleur=POS_TEXTE if x > 0 else NEG_TEXTE if x < 0 else NOIR)
    return C(signe(x, dec), couleur=POS_TEXTE if x > 0 else NEG_TEXTE if x < 0 else NOIR, gras=x != 0)


def cel_victoires(v, n):
    if not n:
        return C("")
    fond = V_TOUT if v == n else V_PLUS if v * 2 > n else V_MOINS if v > 0 else V_ZERO
    return C(f"{v}/{n}", fond=fond, gras=True)


def equipe_courte(libelle):
    """'VAIRES 1 F' -> 'V1F', 'Vaires 3' -> 'V3'."""
    t = (libelle or "").upper().replace("VAIRES", "V").replace("CVTT", "").replace(" ", "")
    return t


def paginer(lignes, n=LIGNES_PAR_IMAGE):
    """Découpe en paquets équilibrés (40 lignes -> 20 + 20 plutôt que 25 + 15)."""
    if len(lignes) <= n:
        return [lignes]
    nb = math.ceil(len(lignes) / n)
    taille = math.ceil(len(lignes) / nb)
    return [lignes[i:i + taille] for i in range(0, len(lignes), taille)]


def _enregistrer(img, dossier, nom):
    chemin = Path(dossier) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    img.save(chemin, optimize=True)
    return chemin


def _nettoyer(dossier, prefixe):
    """Supprime les images d'un précédent lancement (le nombre de pages ou la journée a pu changer)."""
    for f in Path(dossier).glob(f"{prefixe}*.png"):
        f.unlink()


def _genere(donnees):
    if donnees.get("date_reference"):  # archive : l'état à cette date
        return "archive, état au " + date.fromisoformat(donnees["date_reference"]).strftime("%d/%m/%Y")
    try:
        return datetime.fromisoformat(donnees["genere_le"]).strftime("%d/%m/%Y %H:%M")
    except (KeyError, ValueError):
        return ""


NOMS_CHAMPIONNATS = {"france": "Championnat de France", "paris": "Championnat de Paris", "jeunes": "Championnat des jeunes"}
COURTS_CHAMPIONNATS = {"france": "", "paris": "Paris · ", "jeunes": "Jeunes · "}


def _periode(donnees):
    """« phase 1 2026-2027 » (championnat de France) ou « Championnat de Paris 2026-2027 » (une poule sur la saison)."""
    ch = donnees.get("championnat") or "france"
    return f"phase {donnees['phase']} {donnees['saison']}" if ch == "france" else f"{NOMS_CHAMPIONNATS[ch]} {donnees['saison']}"


def _court(donnees):
    """Début du titre d'une image dans la liste de l'espace club : rien (France), « Paris · », « Jeunes · »."""
    return COURTS_CHAMPIONNATS.get(donnees.get("championnat") or "france", "")


def _tableau_pagine(dossier, prefixe, titre, sous_titre, colonnes, lignes, pied, titre_court):
    """Un tableau découpé en plusieurs images si besoin. Renvoie [(chemin, titre)].
    S'il est découpé, il est aussi donné en une seule image verticale (en plus des autres)."""
    paquets = paginer(lignes)
    sorties = []
    for i, paquet in enumerate(paquets, 1):
        r = Rendu(largeur_image(colonnes))
        suffixe = f" ({i}/{len(paquets)})" if len(paquets) > 1 else ""
        r.titre(titre + suffixe, sous_titre)
        r.espace(10)
        r.tableau(colonnes, paquet)
        r.pied(pied)
        nom = f"{prefixe}{'_' + str(i) if len(paquets) > 1 else ''}.png"
        sorties.append((_enregistrer(r.image(), dossier, nom), titre_court + suffixe))
    if len(paquets) > 1:
        # Les titres des colonnes sont répétés aux mêmes endroits que les coupures des images
        # séparées : on les a toujours sous les yeux en faisant défiler.
        r = Rendu(largeur_image(colonnes))
        r.titre(titre, sous_titre)
        r.espace(10)
        for i, paquet in enumerate(paquets):
            if i:
                r.espace(14)
            r.tableau(colonnes, paquet)
        r.pied(pied)
        sorties.append((_enregistrer(r.image(), dossier, f"{prefixe}_complet.png"), f"{titre_court} (image unique)"))
    return sorties


# ---------------------------------------------------------------------------
# Classement virtuel
# ---------------------------------------------------------------------------

def images_virtuel(donnees, dossier):
    _nettoyer(dossier, "classement_virtuel")
    # Championnat de Paris (28/11) : sa colonne de points, et l'équipe de Paris sous l'équipe de France
    avec_paris = any(j.get("paris") or j.get("equipes_paris") for j in donnees["joueurs"])
    largeur_num = 84 if avec_paris else 94
    colonnes = colonnes_egales([Col("#", 44), Col("Joueur", None, "g"), Col("Éq.", 126 if avec_paris else largeur_num)]
                               + [Col(t, largeur_num) for t in ("Pts off.", "Champ.", *(("Paris",) if avec_paris else ()),
                                                                 "Autre", "Total", "Virt.", "Clt", "V/D")], LARGEUR - 2 * MARGE)
    lignes = []
    for i, j in enumerate(donnees["joueurs"], 1):
        clt = j.get("classement_virtuel")
        ecart = (clt - j["classement"]) if clt is not None and j.get("classement") is not None else 0
        a_champ = any(p["championnat"] for p in j["parties"])
        a_paris = any(p.get("paris") for p in j["parties"])
        a_autres = any(not p["championnat"] and not p.get("paris") for p in j["parties"])
        eq_paris = j.get("equipe_paris") or (j.get("equipes_paris") or "").split(",")[0].split(" ")[0]
        lignes.append([
            C(i if j.get("virtuels") is not None else "", couleur=DOUX),
            cel_nom(j.get("nom"), j.get("prenom"), apres=j.get("categorie")),  # licence loisir : sans mention (28/11)
            C(" / ".join(x for x in (equipe_courte(j.get("equipe")), eq_paris) if x), couleur=DOUX),  # « V1 / P1 » (28/11)
            C(fmt(j.get("officiels")) if j.get("officiels") is not None else "—"),
            cel_points(j["championnat"]) if a_champ else C(""),
            *((cel_points(j.get("paris")) if a_paris else C(""),) if avec_paris else ()),
            cel_points(j["autres"]) if a_autres else C(""),
            cel_points(j["total"], fond=True) if j["parties"] else C(""),
            C(fmt(j["virtuels"], 0 if float(j["virtuels"]).is_integer() else 1) if j.get("virtuels") is not None else "—",
              gras=True),
            C(clt if clt is not None else "", gras=bool(ecart), couleur=POS_TEXTE if ecart > 0 else NEG_TEXTE if ecart < 0 else NOIR,
              icone="monte" if ecart > 0 else "descend" if ecart < 0 else None),
            C(f"{j['v']}/{j['d']}" if j["parties"] else "", couleur=DOUX),
        ])
    sous = f"{donnees['club']['nom']} · phase {donnees['phase']} {donnees['saison']} · toutes compétitions · estimation · {_genere(donnees)}"
    pied = ("Virt. = estimation des points virtuels : points officiels + points gagnés ou perdus depuis le début de la phase "
            "(championnat, critérium, tournois...) ; seule la situation mensuelle publiée par la FFTT est officielle. "
            + ("Paris = championnat de Paris (coefficient 0,75) ; Éq. : l'équipe de France, puis celle de Paris (V1 / P1). Autre = les autres "
               "compétitions. " if avec_paris else "")
            + "Clt : ▲ ▼ = changement de classement. V/D = victoires / défaites.")
    return _tableau_pagine(dossier, "classement_virtuel", "Classement virtuel", sous, colonnes, lignes, pied,
                           "Classement virtuel")


# ---------------------------------------------------------------------------
# Résultats des joueurs de Vaires
# ---------------------------------------------------------------------------

def images_resultats(donnees, dossier, prefixe=""):
    """Résultats de la dernière journée et cumul ; prefixe « paris_ » : celles du championnat de Paris."""
    _nettoyer(dossier, f"{prefixe}resultats_")
    sorties = []
    if not donnees.get("journees"):
        return sorties
    sous_base = f"{donnees['club']['nom']} · {_periode(donnees)}"
    court = _court(donnees)
    derniere = donnees["journees"][-1]
    j = derniere["numero"]
    lignes_j = sorted((l for l in donnees["lignes"] if l["journee"] == j),
                      key=lambda l: (-l["delta"], -(l["total"] or 0), l["joueur"]))
    virt = donnees.get("virtuels_club")  # classement virtuel du club (toutes compétitions), par licence
    colonnes = colonnes_egales([Col("Éq.", 64), Col("Joueur", None, "g"), Col("Points", 88), Col("+/-", 92),
                                Col("Vict.", 78), Col("Meilleure\nvictoire", 140), Col("Virt." if virt else f"Points\nJ{j}", 104),
                                Col("Total", 92)], LARGEUR - 2 * MARGE)
    lignes = []
    for l in lignes_j:
        nom, prenom = _nom_prenom(l["joueur"])
        # Deux rencontres la même journée (masculine le vendredi, féminine le samedi) : deux lignes, chacune
        # rappelant l'autre, sinon la seconde passe inaperçue (elles ne se suivent pas dans le tri).
        aussi = " · ".join(f"+ {equipe_courte(a['equipe'])} {signe(a['delta'], 1)}" for a in l.get("autres") or [])
        lignes.append([
            C(equipe_courte(l["equipe"]), couleur=DOUX),
            cel_nom(nom, prenom, apres=aussi or None),
            C(fmt(l["points"])),
            cel_points(l["delta"], fond=True, dec=1),
            cel_victoires(l["v"], l["matchs"]),
            C(signe(l["meilleure"], 0), apres=f"({fmt(l['meilleure_adv'])})") if l.get("meilleure") is not None else C(""),
            C(fmt(virt.get(l["licence"]), 1) if virt else fmt(l["apres"], 1), gras=True),
            cel_points(l["total"], dec=1),
        ])
    dates = ", ".join(jour_fr(x) for x in derniere["dates"])
    sorties += _tableau_pagine(
        dossier, f"{prefixe}resultats_J{j}", f"Résultats de la J{j}", f"{sous_base} · {dates} · {_genere(donnees)}",
        colonnes, lignes,
        "Trié par points gagnés sur la journée. "
        + ("Virt. = classement virtuel du club (toutes compétitions, le même que sa page). Total = points gagnés dans ce championnat depuis la J1. "
           if virt else f"Points J{j} = classement virtuel estimé (points officiels + total depuis la J1). ")
        + 
        "Meilleure victoire = écart avec le mieux classé des joueurs battus (ses points)."
        + (" « + V1F … » : aussi aligné(e) dans cette équipe pour la journée (voir son autre ligne) ; "
           "Points et Total se cumulent dans l'ordre des dates." if any(l.get("autres") for l in lignes_j) else "")
        + (f" Coefficient {fmt(donnees.get('coefficient'), 2)} du championnat." if court else ""),
        f"{court}Résultats J{j}")

    js = [x["numero"] for x in donnees["journees"]]
    cumuls = sorted(donnees["cumuls"], key=lambda c: (-c["total"], -c["points"], c["joueur"]))
    larg_j = 84 if len(js) <= 4 else 76
    colonnes = colonnes_egales([Col("Éq.", 80), Col("Joueur", None, "g"), Col("Points", 84)]
                               + [Col(f"J{n}", larg_j) for n in js]
                               + [Col("Total", 92), Col("Virt.", 104), Col("Vict.", 74)], LARGEUR - 2 * MARGE)
    lignes = []
    for c in cumuls:
        nom, prenom = _nom_prenom(c["joueur"])
        par_j = {int(k): v for k, v in c["journees"].items()}
        lignes.append([
            C(", ".join(equipe_courte(e) for e in c["equipes"]), couleur=DOUX),
            cel_nom(nom, prenom),
            C(fmt(c["points"])),
            *[C(signe(par_j[n], 1), couleur=POS_TEXTE if par_j[n] > 0 else NEG_TEXTE if par_j[n] < 0 else NOIR)
              if n in par_j else C("") for n in js],
            cel_points(c["total"], fond=True, dec=1),
            C(fmt(virt.get(c["licence"]) if virt else c["virtuels"], 1), gras=True),
            cel_victoires(c["v"], c["matchs"]),
        ])
    sorties += _tableau_pagine(
        dossier, f"{prefixe}resultats_cumul", f"Cumul J1 à J{js[-1]}",
        f"{sous_base} · {'championnat par équipes' if not court else 'toutes les journées'} · {_genere(donnees)}",
        colonnes, lignes, "Trié par points gagnés au total depuis la J1. "
        + ("Virt. = classement virtuel du club (toutes compétitions)." if virt else "Virt. = points officiels + total."), f"{court}Résultats : cumul")
    return sorties


# ---------------------------------------------------------------------------
# Feuilles de match : une image par rencontre de la dernière journée
# ---------------------------------------------------------------------------

def _cel_joueurs(joueurs, gras=False):
    """Joueur d'une partie (avec ses points), ou les deux joueurs d'un double."""
    if len(joueurs) == 1:
        j = joueurs[0]
        return cel_nom(j["nom"], j["prenom"], apres=fmt(j["points"]) if j.get("points") else None, gras=gras)
    noms = [j["nom"] for j in joueurs]
    return C(" / ".join(noms) or "—", align="g", gras=gras, alternatives=[" / ".join(n.split()[0] for n in noms if n)])


def images_rencontres(donnees, dossier, prefixe=""):
    """Une image par rencontre de la dernière journée ; championnat de Paris (prefixe « paris_ ») : les parties
    rangées par groupe de 3 joueurs, le score en points-parties (6, 5 ou 4 par partie gagnée selon le groupe)."""
    _nettoyer(dossier, f"{prefixe}rencontres_")
    court = _court(donnees)
    sorties = []
    if not donnees.get("journees"):
        return sorties
    j = donnees["journees"][-1]
    colonnes = colonnes_egales([Col("Vaires", None, "g"), Col("", 92), Col("Adversaire", None, "g"), Col("Manches", 372)],
                               LARGEUR - 2 * MARGE)
    for r in [x for x in donnees["rencontres"] if x["journee"] == j and x["parties"]]:
        lignes = []
        groupes = {g["numero"]: g for g in r.get("groupes") or []}
        vu = None
        for p in r["parties"]:
            if len(groupes) > 1 and p.get("groupe") != vu:  # Paris : une ligne de titre par groupe de 3 joueurs
                vu = p.get("groupe")
                g = groupes.get(vu) or {"score": [0, 0], "points": [0, 0], "bareme": 0}
                lignes.append([C(f"Groupe {vu}", gras=True, align="g"), C(f"{g['score'][0]}-{g['score'][1]}", gras=True),
                               C(f"{g['points'][0]}-{g['points'][1]} points (×{g['bareme']})", couleur=DOUX, align="g"),
                               C("")])
            sets = [s for s in p["sets"] if None not in s]
            g = p["gagne"]
            fond, couleur = (POS_FOND, POS_TEXTE) if g else (NEG_FOND, NEG_TEXTE) if g is False else (PUCE_FOND, DOUX)
            resultat = (f"{sum(a > b for a, b in sets)}-{sum(b > a for a, b in sets)}" if sets
                        else "forf." if p["forfait"] else "—")
            manches = (C(puces=[(f"{a}-{b}", POS_FOND if a > b else NEG_FOND, POS_TEXTE if a > b else NEG_TEXTE)
                                for a, b in sets], taille_puces=21) if sets
                       else C("forfait" if p["forfait"] else "", couleur=DOUX))
            lignes.append([_cel_joueurs(p["nous"], gras=g is True), C(puces=[(resultat, fond, couleur)], taille_puces=21),
                           _cel_joueurs(p["eux"], gras=g is False), manches])
        nous, eux = r["score"]
        pp = r.get("points_partie") or [None, None]
        if court and None not in pp:  # Paris : le résultat de la rencontre se lit en points-parties
            nous, eux = pp
        issue = "victoire" if nous > eux else "défaite" if nous < eux else "nul"
        equipe = r["equipe"].replace("VAIRES", "Vaires")
        img = Rendu()
        img.titre(f"{equipe} · {issue} {nous}-{eux}",
                  f"{court}J{j} · {jour_fr(r['date'])} · {'reçoit' if r['domicile'] else 'se déplace à'} {r['adversaire']} · {r['division']}")
        img.espace(10)
        img.tableau(colonnes, lignes)
        if r["bilan"]:
            img.espace(4)
            img.texte("Bilan : " + " · ".join(f"{nom_alternatives(b['nom'], b['prenom'])[1][0]} {b['v']}/{b['n']}"
                                              for b in r["bilan"]), 19, NOIR)
        t, d = r.get("totaux"), r.get("totaux_doubles")
        if t and sum(t["manches"]):
            img.texte(f"Manches gagnées : Vaires {t['manches'][0]} – {t['manches'][1]} {r['adversaire']} · "
                      f"Points marqués : {t['points'][0]} – {t['points'][1]}", 19, NOIR)
            precisions = ([f"Doubles : manches {d['manches'][0]}-{d['manches'][1]}, points {d['points'][0]}-{d['points'][1]}"]
                          if d and sum(d["manches"]) else [])
            if t["sans_detail"]:
                precisions.append(f"{t['sans_detail']} partie(s) sans le détail des manches")
            if precisions:
                img.texte(" · ".join(precisions), 17, DOUX)
        img.pied(("Championnat de Paris : groupes de 3 joueurs, 9 parties par groupe ; une partie gagnée rapporte 6 points en "
                  "groupe 1, 5 en groupe 2, 4 en groupe 3 (le score de la rencontre). " if court and r.get("groupes") else "")
                 + "Manches dans l'ordre, score de Vaires en premier (vert : manche gagnée par Vaires). "
                 "En gras : le vainqueur de la partie.")
        nom = f"{prefixe}rencontres_J{j}_{equipe_courte(r['equipe'])}.png"
        sorties.append((_enregistrer(img.image(), dossier, nom), f"{court}{equipe} : feuille de match J{j}"))
    return sorties


def image_recap(donnees, dossier_import, dossier, prefixe="", jeunes=None):
    """Récapitulatif de la journée sur le modèle de l'image du club (voir recap.py) ; `jeunes` : les équipes jeunes
    ajoutées à celui de Paris."""
    from .recap import image_recap as dessiner
    return dessiner(donnees, dossier_import, dossier, prefixe, jeunes=jeunes)


def image_top_club(donnees, dossier_import, dossier):
    """Affiche « TOP CLUB » du classement virtuel, à imprimer (voir top_club.py)."""
    from .top_club import image_top_club as dessiner
    return dessiner(donnees, dossier_import, dossier)


def image_programme(donnees, dossier, aujourdhui=None):
    """Programme des équipes de Vaires (France, Paris, jeunes) en une image au format téléphone (voir programme.py)."""
    from .programme import image_programme as dessiner
    return dessiner(donnees, dossier, aujourdhui)


def image_paris(dossier, aujourdhui=None):
    """Infographie du championnat de Paris au format téléphone (voir infographie_paris.py)."""
    from .infographie_paris import image_paris as dessiner
    return dessiner(dossier, aujourdhui)


def image_classements(donnees, dossier_import, dossier, prefixe=""):
    """Classements des poules de toutes les équipes de Vaires (voir classements.py)."""
    from .classements import image_classements as dessiner
    return dessiner(donnees, dossier_import, dossier, prefixe)


def _nom_prenom(complet):
    """'DELOBELLE Jérôme' -> ('DELOBELLE', 'Jérôme')."""
    mots = (complet or "").split()
    i = 0
    while i < len(mots) - 1 and mots[i] == mots[i].upper():
        i += 1
    return " ".join(mots[:i]) or complet, " ".join(mots[i:])


# ---------------------------------------------------------------------------
# Effectif de Vaires : brûlages
# ---------------------------------------------------------------------------

def _brulage(j, n):
    b = j.get("brulage") or {}
    return b.get(n) or b.get(str(n)) or {}


def _images_disponibles(equipe, joueurs, sous_base, dossier, prefixe="", seuil=2, court=""):
    """Joueurs qui peuvent jouer dans l'équipe, triés par points : déjà joué où, et remarque. Championnat de Paris
    (prefixe « paris_ », seuil 3) : les joueurs non brûlés pour l'équipe."""
    n, feminine = equipe["numero"], equipe["championnat"] == "F"
    colonnes = colonnes_egales([Col("Joueur", None, "g"), Col("Clt", 64), Col("Pts", 86), Col("A joué", 230),
                                Col("Remarque", 330, "g")], LARGEUR - 2 * MARGE)
    lignes = []
    for j in joueurs:
        matchs = [m for m in j.get("matchs", []) if (m["ch"] == "F") == feminine]
        compte = Counter(m["n"] for m in matchs)
        joue = C(puces=[(f"V{k}{'F' if feminine else ''}" + (f" ×{c}" if c > 1 else ""),
                         FILLE_FOND if feminine else PUCE_FOND, FILLE_TEXTE if feminine else NOIR)
                        for k, c in sorted(compte.items())][:4]) if compte else C(
            "pas encore alignée" if feminine else "pas encore aligné", couleur=DOUX)
        remarques, alerte = (["nouvel inscrit"] if j.get("nouveau") else []), False
        if feminine:
            masculin = Counter(m["n"] for m in j.get("matchs", []) if m["ch"] == "M")
            if masculin:
                remarques.append("aussi en masculin : " + ", ".join(f"V{k}" + (f" ×{c}" if c > 1 else "")
                                                                    for k, c in sorted(masculin.items())))
        else:
            fortes = _brulage(j, n).get("plus_fortes") or []
            if fortes and len(fortes) == seuil - 1:
                remarques.append(f"{len(fortes)} match{'s' if len(fortes) > 1 else ''} en "
                                 + ", ".join(f"V{x}" for x in fortes) + " : plus qu'1")
                alerte = True
            hab = j.get("habituelle")
            if hab and hab < n:
                remarques.append(f"renfort (habituellement V{hab})")
            elif hab and hab > n:
                remarques.append(f"habituellement V{hab}")
        lignes.append([
            cel_nom(j.get("nom"), j.get("prenom"), apres=j.get("categorie")),
            C(_clt(j) or "", gras=True), C(fmt(_pts(j)) if _pts(j) else "", couleur=DOUX), joue,
            # L'alerte « plus qu'1 » d'abord ; une seconde remarque passe en petit dessous
            C(remarques[0] if remarques else "", couleur=ATT_TEXTE if alerte else DOUX, gras=alerte, align="g",
              sous=" · ".join(remarques[1:]) or None),
        ])
    qui = "joueuses" if feminine else "joueurs"
    titre = f"{court}{equipe['nom_court']} : {qui} disponibles"
    sous_titre = f"{len(lignes)} {qui} · {sous_base}"
    pied = ("Toutes les joueuses du club peuvent jouer en équipe féminine (pas de brûlage en championnat féminin), "
            "du mieux classée à la moins bien classée. A joué : rencontres de la phase en équipe féminine."
            if feminine else
            f"Joueurs non brûlés pour la {n}, du mieux classé au moins bien classé. A joué : équipes et nombre de "
            f"rencontres {'cette saison' if prefixe else 'cette phase'}. « Plus qu'1 » : un match de plus dans une équipe "
            f"plus forte que la {n} et le joueur sera brûlé pour {equipe['nom_court']}."
            + (" Championnat de Paris : un joueur brûlé peut encore jouer, mais un seul par groupe de 3 (règlement, article 12)."
               if prefixe == "paris_" else ""))
    if not lignes:
        return []
    nom_court = equipe["nom_court"].replace("Vaires ", "V").replace(" ", "")
    return _tableau_pagine(dossier, f"{prefixe}effectif_disponibles_{nom_court}", titre, sous_titre, colonnes, lignes, pied, titre)


def images_effectif(donnees, dossier, prefixe=""):
    """Effectif du club, puis pour chaque équipe (sauf la 1) ses joueurs disponibles et ses brûlés. Championnat de
    Paris (prefixe « paris_ ») : brûlé après 3 matchs en équipes plus fortes (donnees["seuil_brulage"])."""
    _nettoyer(dossier, f"{prefixe}effectif_")
    seuil, court = donnees.get("seuil_brulage", 2), _court(donnees)
    paris = prefixe == "paris_"
    sorties = []
    masc = [e for e in donnees["equipes"] if e["championnat"] == "M"]
    fem = [e for e in donnees["equipes"] if e["championnat"] == "F"]
    actifs = [j for j in donnees["joueurs"] if j.get("renouvele") and not j.get("loisir")]
    journees = sorted({m["j"] for j in actifs for m in j.get("matchs", [])})
    sous_base = f"{donnees['club']['nom']} · {_periode(donnees)} · {_genere(donnees)}"

    # Vue du club : équipes jouées à chaque journée, puis ✓ / flamme pour chaque équipe
    larg_j = 52 if len(journees) <= 5 else 46
    colonnes = colonnes_egales(
        [Col("Joueur", None, "g"), Col("Pts", 72)] + [Col(f"J{n}", larg_j) for n in journees]
        + [Col(e["nom_court"].replace("Vaires ", "V"), 58) for e in masc]
        + [Col(e["nom_court"].replace("Vaires ", "V").replace(" ", ""), 58) for e in fem], LARGEUR - 2 * MARGE)
    lignes = []
    for j in actifs:
        pts = j.get("points") or j.get("points_mensuels")
        cel_j = []
        for n in journees:
            ms = [m for m in j.get("matchs", []) if m["j"] == n]
            puces = [(f"{m['n']}F" if m["ch"] == "F" else str(m["n"]),
                      FILLE_FOND if m["ch"] == "F" else PUCE_FOND, FILLE_TEXTE if m["ch"] == "F" else NOIR) for m in ms]
            cel_j.append(C(puces=puces[:2]) if puces else C(""))
        cel_m = [C(icone="flamme" if _brulage(j, e["numero"]).get("brule") else "ok") for e in masc]
        cel_f = [C(icone="ok") if j.get("sexe") == "F" else C("—", couleur=BORD) for _ in fem]
        lignes.append([cel_nom(j.get("nom"), j.get("prenom"), apres=j.get("categorie")), C(fmt(pts) if pts else "", couleur=DOUX),
                       *cel_j, *cel_m, *cel_f])
    sorties += _tableau_pagine(
        dossier, f"{prefixe}effectif_club", "Effectif : qui peut jouer où ?", sous_base, colonnes, lignes,
        ("J1, J2... : équipe jouée à chaque journée. Coche = pas brûlé pour l'équipe ; flamme = brûlé (3 matchs ou plus "
         "dans des équipes plus fortes) : il peut encore y jouer, mais un seul brûlé par groupe de 3 (règlement de la "
         "ligue, article 12)." if paris else
         "J1, J2... : équipe jouée à chaque journée (F = équipe féminine). Coche = peut jouer dans l'équipe ; "
         "flamme = brûlé (2 matchs en équipes plus fortes). Les matchs en équipe féminine ne comptent pas pour le "
         "brûlage masculin."), f"{court}Effectif : club")

    # Une image par équipe masculine (sauf la 1, où tout le monde peut jouer) : les joueurs disponibles,
    # du mieux classé au moins bien classé, puis les joueurs brûlés
    for e in masc[1:]:
        n = e["numero"]
        sorties += _images_disponibles(e, [j for j in actifs if not _brulage(j, n).get("brule")], sous_base, dossier,
                                       prefixe, seuil, court)
        brules = [j for j in actifs if _brulage(j, n).get("brule")]
        colonnes = colonnes_egales([Col("Joueur", None, "g"), Col("Pts", 88), Col("Matchs en équipes\nplus fortes", 290),
                                    Col("Peut encore\njouer en", 230)], LARGEUR - 2 * MARGE)
        lignes = []
        for j in brules:
            pts = j.get("points") or j.get("points_mensuels")
            plus_fortes = sorted(_brulage(j, n).get("plus_fortes") or [])
            possibles = [x["numero"] for x in masc if not _brulage(j, x["numero"]).get("brule")]
            lignes.append([
                cel_nom(j.get("nom"), j.get("prenom"), apres=j.get("categorie")),
                C(fmt(pts) if pts else "", couleur=DOUX),
                C(puces=[(f"V{p}", NEG_FOND, NEG_TEXTE) for p in plus_fortes[:6]]),
                C(", ".join(f"V{p}" for p in possibles), couleur=OK_TEXTE),
            ])
        titre = f"{court}{e['nom_court']} : joueurs brûlés"
        if not lignes:
            r = Rendu()
            r.titre(titre, sous_base)
            r.espace(10)
            r.texte(f"Aucun joueur brûlé pour {e['nom_court']} pour le moment.", 22, NOIR)
            sorties.append((_enregistrer(r.image(), dossier, f"{prefixe}effectif_brules_V{n}.png"), titre))
            continue
        sorties += _tableau_pagine(
            dossier, f"{prefixe}effectif_brules_V{n}", titre, sous_base, colonnes, lignes,
            (f"Ces joueurs ont joué 3 matchs ou plus dans des équipes plus fortes que la {n} : ils peuvent encore jouer "
             f"en {e['nom_court']}, mais un seul par groupe de 3 (deux brûlés dans un même groupe : tous deux non "
             f"qualifiés ; règlement de la ligue, article 12)." if paris else
             f"Ces joueurs ont joué 2 matchs dans des équipes plus fortes que la {n} : ils ne peuvent plus jouer en "
             f"{e['nom_court']} cette phase."), titre)
    # Équipe féminine : toutes les joueuses (pas de brûlage en championnat féminin)
    for e in fem:
        sorties += _images_disponibles(e, [j for j in actifs if j.get("sexe") == "F"], sous_base, dossier)
    return sorties



# ---------------------------------------------------------------------------
# Adversaires : prochaine journée et prochain adversaire de chaque équipe
# ---------------------------------------------------------------------------

def _date_renc(r):
    return r.get("date_reelle") or r.get("date")


def _salle(donnees, r):
    club = donnees["club"] if r["vaires_domicile"] else donnees["clubs"].get((r.get("adversaire") or {}).get("club"), {})
    s = (club or {}).get("salle") or r.get("salle") or {}
    if r["vaires_domicile"]:
        return s.get("nom") or ""
    return ", ".join(x for x in (s.get("nom"), s.get("adresse"), " ".join(y for y in (s.get("cp"), s.get("ville")) if y))
                     if x) or "adresse inconnue"


def _pts(j):
    return j.get("points") if j.get("points") is not None else j.get("points_mensuels")


def _clt(j):
    if j.get("classement") is not None:
        return j["classement"]
    p = _pts(j)
    return max(5, p // 100) if p else None


def _note_liste(club, donnees):
    """Date de la liste des licenciés du club adverse (les inscriptions plus récentes n'y sont pas)."""
    if not club.get("date_effectif"):
        return ""
    quand = datetime.fromisoformat(club["date_effectif"])
    try:
        age = (datetime.fromisoformat(donnees["genere_le"]) - quand).days
    except (KeyError, ValueError):
        age = 0
    nb = sum(1 for j in club.get("joueurs", []) if j.get("nouveau"))
    return (f" Liste des licenciés du club du {quand:%d/%m}"
            + (f" (il y a {age} jours : relancer la mise à jour depuis le PC pour voir les nouveaux inscrits)" if age > 10 else "")
            + (f" ; « nouvel inscrit » (ou « nouveau ») : inscrit ou réinscrit depuis la liste précédente ({nb})" if nb else "") + ".")


def _cel_forme(f):
    """« 12/12 +46 » : parties gagnées sur parties jouées, points gagnés ou perdus (toutes compétitions)."""
    if not f:
        return C("")
    n = f["v"] + f["d"]
    if not n:
        return C("0 partie", couleur=DOUX)
    pts = round(f["points"])
    return C(f"{f['v']}/{n} {signe(pts) if pts else '±0'}", gras=True,
             couleur=POS_TEXTE if pts > 0 else NEG_TEXTE if pts < 0 else NOIR)


def _hors_championnat(f):
    """« critérium 3/3 · tournois 2/5 » : compétitions individuelles jouées cette phase (les autres
    compétitions par leurs deux premiers mots : « Top Jeune 2/3 »)."""
    noms = {"Critérium fédéral": "critérium", "Tournois": "tournois"}
    return " · ".join(f"{noms.get(c['nom']) or ' '.join(c['nom'].split()[:2])} {c['v']}/{c['v'] + c['d']}"
                      for c in (f or {}).get("competitions", []) if c["nom"] != "Championnat")


ECART_MEILLEUR = 200  # meilleur classement mis en évidence : au moins deux classements au-dessus d'aujourd'hui (comme la page)


def _cel_meilleur(j):
    """« 1 452 (2006) » : meilleur classement du joueur (points officiels d'une phase) et son année, en
    orange et en gras quand il a été classé au moins deux classements au-dessus de ses points actuels."""
    m = j.get("meilleur") or {}
    if not m.get("points"):
        return C("")
    haut = bool(_pts(j)) and m["points"] - _pts(j) >= ECART_MEILLEUR
    return C(fmt(m["points"]), apres=f"({m['annee']})" if m.get("annee") else None,
             couleur=ATT_TEXTE if haut else DOUX, gras=haut)


def images_adversaires(donnees, dossier, aujourdhui=None):
    _nettoyer(dossier, "adversaires_")
    auj = (aujourdhui or date.today()).isoformat()
    sorties = []
    prochaines = []
    for e in donnees["equipes"]:
        r = next((r for r in e.get("rencontres", []) if (_date_renc(r) or "") >= auj and r.get("adversaire")), None)
        if r:
            prochaines.append((e, r))
    if not prochaines:
        return sorties
    sous_base = f"{donnees['club']['nom']} · phase {donnees['phase']} {donnees['saison']} · {_genere(donnees)}"

    # 1. La prochaine journée (semaine de la première rencontre à venir)
    premiere = min(_date_renc(r) for _, r in prochaines)
    lundi = date.fromisoformat(premiere) - timedelta(days=date.fromisoformat(premiere).weekday())
    dimanche = lundi + timedelta(days=6)
    semaine = []
    for e in donnees["equipes"]:
        for r in e.get("rencontres", []):
            if lundi.isoformat() <= (_date_renc(r) or "") <= dimanche.isoformat():
                semaine.append((e, r))
    semaine.sort(key=lambda x: (_date_renc(x[1]), x[0]["championnat"] == "F", x[0]["numero"]))
    journees = sorted({r["journee"] for _, r in semaine})
    colonnes = colonnes_egales([Col("Équipe", 120, "g"), Col("Date", 150), Col("Adversaire et lieu", None, "g"),
                                Col("", 86)], LARGEUR - 2 * MARGE)
    lignes = []
    for e, r in semaine:
        dom = r["vaires_domicile"]
        lignes.append([
            C(e["nom_court"], gras=True, align="g"),
            C(jour_fr(_date_renc(r)), sous=r.get("heure") or ""),
            C(r["adversaire"]["libelle"], gras=True, sous=_salle(donnees, r)) if r.get("adversaire")
            else C("exempt", couleur=DOUX),
            C(puces=[("DOM", DOM_FOND, DOM_TEXTE) if dom else ("EXT", EXT_FOND, EXT_TEXTE)]) if r.get("adversaire") else C(""),
        ])
    titre = f"Semaine du {jour_fr(lundi.isoformat())} au {jour_fr(dimanche.isoformat())} · " + ", ".join(f"J{n}" for n in journees)
    r_ = Rendu()
    r_.titre(titre, sous_base)
    r_.espace(10)
    r_.tableau(colonnes, lignes)
    sorties.append((_enregistrer(r_.image(), dossier, "adversaires_prochaine_journee.png"), "Prochaine journée"))

    # 2. Le prochain adversaire de chaque équipe : composition probable, renforts, pas encore joué.
    # L'image prend la largeur de son contenu (pas de colonne vide) : plus lisible sur un téléphone.
    for e, r in prochaines:
        a = r.get("analyse")
        club = donnees["clubs"].get(r["adversaire"]["club"]) or {}
        par_id = {j["id"]: j for j in club.get("joueurs", [])}
        dom = r["vaires_domicile"]
        titre = f"{e['nom_court']} · J{r['journee']} · {jour_fr(_date_renc(r))} {r.get('heure') or ''}".strip()
        sous_titre = f"{'reçoit' if dom else 'se déplace à'} {r['adversaire']['libelle']} · {_salle(donnees, r)}"
        if not a:
            img = Rendu()
            img.titre(titre, sous_titre)
            img.espace(6)
            img.texte("Effectif de l'adversaire inconnu (club absent des données).", 20, NOIR)
        else:
            pl = r.get("placements") or {}
            places = pl.get("joueurs") or {}

            def lignes_joueurs(ids, info=None):
                sortie = []
                for jid in ids:
                    j = par_id.get(jid)
                    if not j:
                        continue
                    # Dernière colonne (remarques) sur deux lignes plutôt que coupée par « … » : l'équipe où il a
                    # joué en haut, le détail dessous ; nouvel inscrit du club (depuis sa liste précédente) : en vert
                    # (« nouveau » si la colonne est étroite), ou dessous s'il y a déjà une remarque.
                    # Compétitions individuelles jouées cette phase (critérium, tournois...) : sous le nom.
                    remarque, detail = (info or {}).get(jid) or ("", None)
                    nouveau = bool(j.get("nouveau"))
                    dessous = " · ".join(t for t in ("nouvel inscrit" if nouveau and remarque else "", detail or "") if t)
                    cel_remarque = (C(remarque, couleur=DOUX, align="g", sous=dessous or None) if remarque else
                                    C("nouvel inscrit", couleur=OK_TEXTE, gras=True, align="g", alternatives=("nouveau",))
                                    if nouveau else C(""))
                    nom_j = cel_nom(j.get("nom"), j.get("prenom"), apres="F" if j.get("sexe") == "F" else None)
                    nom_j.sous = _hors_championnat(j.get("forme")) or None
                    sortie.append([
                        nom_j,
                        C(_clt(j) or "", gras=True), C(fmt(_pts(j)) if _pts(j) else "", couleur=DOUX),
                        _cel_meilleur(j),
                        C(j.get("categorie") or "", couleur=DOUX),
                        _cel_forme(j.get("forme")),
                        C(resume_joueur(places.get(jid), pl.get("libelles")), couleur=NOIR, align="g"),
                        cel_remarque,
                    ])
                return sortie

            def ou_aucun(lignes, texte="aucun"):
                return lignes or [[C(texte, couleur=DOUX, align="g"), C(), C(), C(), C(), C(), C(), C()]]

            num = r["adversaire"].get("numero")
            # Renfort : les équipes plus fortes où il a joué, et dessous combien de fois il a déjà joué dans celle-ci
            renforts = {x["id"]: ("a joué en " + ", ".join(str(n) for n in x["equipes"]),
                                  f"déjà {x['dans_equipe']}× en {num}" if x.get("dans_equipe") else None)
                        for x in a.get("renforts", [])}
            pas_joue = [jid for jid in a.get("non_alignes", []) if jid not in a["probable"]]
            autres = a.get("autres_habitues") or []
            montees = a.get("montees") or []
            tableaux = [
                ("Composition probable", "estimation", ou_aucun(lignes_joueurs(a["probable"]), "—")),
                *([(f"Aussi alignés en équipe {num}", "hors composition probable", lignes_joueurs(autres[:8]))]
                  if autres else []),
                ("Renforts possibles", "ont joué en équipe plus forte, non brûlés",
                 ou_aucun(lignes_joueurs([x["id"] for x in a.get("renforts", [])][:8], renforts))),
                *([("Peuvent monter des équipes du dessous",
                    f"les 5 mieux classés sur {len(montees)}" if len(montees) > 5 else None,
                    lignes_joueurs([x["id"] for x in montees][:5],
                                   {x["id"]: ("joue en " + ", ".join(str(n) for n in x["equipes"]), None) for x in montees}))]
                  if montees else []),
                ("Pas encore joué cette phase", f"les 8 mieux classés sur {len(pas_joue)}" if len(pas_joue) > 8 else None,
                 ou_aucun(lignes_joueurs(pas_joue[:8]))),
            ]
            toutes = [l for _, _, lignes in tableaux for l in lignes]
            # Colonnes : Clt, Pts et Cat. toujours ; les autres (meilleur classement, forme, positions déjà
            # occupées, équipes des renforts) retirées si elles sont vides. Largeur : celle de leur contenu.
            colonnes_fiche = [(1, "Clt", 70, "c"), (2, "Pts", 90, "c"), (3, "Meilleur", None, "c"), (4, "Cat.", 80, "c"),
                              (5, "Phase", None, "g"), (6, "Placé", None, "g"), (7, "", None, "g")]
            garder = [i for i, _, fixe, _ in colonnes_fiche if fixe or any(l[i].texte for l in toutes)]
            nom = max(NOM_MIN, max(largeur_naturelle(l[0]) for l in toutes) + 6)

            def largeurs():
                larg = {i: max([largeur_naturelle(l[i]) for l in toutes if l[i].texte] or [0]) for i in garder}
                return [Col(titre_col, fixe or max(larg[i], largeur_texte(titre_col, 19)) + 14, align)
                        for i, titre_col, fixe, align in colonnes_fiche if i in garder]
            fixes = largeurs()
            # Meilleur classement : l'année à côté des points (« 1 452 (2006) ») si l'image a la place, sinon
            # dessous (colonne plus étroite, lignes un peu plus hautes) : le nom et les autres colonnes restent lisibles
            # (la dernière colonne, les remarques, peut céder sa place jusqu'à 140 points : voir plus bas)
            souple = lambda: max(0, fixes[-1].largeur - 140) if fixes[-1].titre == "" else 0
            if 3 in garder and nom + sum(c.largeur for c in fixes) + 2 * MARGE - souple() > LARGEUR:
                for l in toutes:
                    if l[3].apres:
                        l[3].sous, l[3].apres = l[3].apres.strip("()"), None
                fixes = largeurs()
            tableaux = [(t_, d_, [[l[0]] + [l[i] for i in garder] for l in lignes]) for t_, d_, lignes in tableaux]
            largeur = min(LARGEUR, max(FICHE_MIN, round(nom + sum(c.largeur for c in fixes) + 2 * MARGE)))
            # Où l'adversaire a placé ses joueurs à chacune de ses rencontres (position = A ou W, ...)
            lignes_pl = []
            for x in pl.get("rencontres") or []:
                cellules = [C(f"J{x['journee']}", sous="dom." if x.get("domicile") else "ext.", gras=True, align="g")]
                for jid in x["places"]:
                    j = par_id.get(jid) if jid else None
                    cellules.append(cel_nom(j.get("nom"), j.get("prenom")) if j else C("—" if not jid else jid, couleur=DOUX))
                lignes_pl.append(cellules)
            if lignes_pl:  # une colonne par position : l'image s'élargit un peu si les noms l'exigent
                nom_pl = min(210, max(largeur_naturelle(c) for l in lignes_pl for c in l[1:]) + 10)
                largeur = min(LARGEUR, max(largeur, round(RENC_PL + pl["format"] * nom_pl + 2 * MARGE)))
            # Trop large pour l'image : la dernière colonne (remarques) rétrécit, son texte est réduit,
            # plutôt que de déborder de l'image (le nom garde au moins NOM_MIN)
            trop = NOM_MIN + sum(c.largeur for c in fixes) + 2 * MARGE - largeur
            if trop > 0 and fixes[-1].titre == "":
                fixes[-1].largeur = max(min(140, fixes[-1].largeur), fixes[-1].largeur - trop)
            colonnes = colonnes_egales([Col("Joueur", None, "g")] + fixes, largeur - 2 * MARGE)
            # Rien ne doit sortir de l'image : si les colonnes ne tiennent toujours pas, l'image s'élargit
            largeur = max(largeur, round(sum(c.largeur for c in colonnes) + 2 * MARGE))
            img = Rendu(largeur)
            img.titre(titre, sous_titre)
            img.espace(6)
            for t_, d_, lignes in tableaux:
                img.section(t_, d_)
                img.tableau(colonnes, lignes)
            if a.get("brules"):
                img.texte(f"{len(a['brules'])} joueur(s) brûlé(s) ou indisponible(s) pour cette rencontre : détail sur la page.", 17)
            if lignes_pl:
                img.section("Placement aux rencontres jouées", f"{r['adversaire']['libelle']} aura les lettres "
                            + (("W, X, Y, Z" if pl["format"] == 4 else "X, Y, Z") if dom else
                               ("A, B, C, D" if pl["format"] == 4 else "A, B, C")))
                largeur_pl = (largeur - 2 * MARGE - RENC_PL) / pl["format"]
                img.tableau([Col("Renc.", RENC_PL, "g")] + [Col(l, largeur_pl, "g") for l in pl["libelles"]], lignes_pl)
        avec_forme = any(j.get("forme") for j in club.get("joueurs", []))
        avec_meilleur = any((j.get("meilleur") or {}).get("points") for j in club.get("joueurs", []))
        img.pied("Composition probable : estimation à partir des rencontres déjà jouées par le club adverse."
                 + (f" Meilleur : son meilleur classement (points officiels d'une phase) et l'année ; en orange : au moins"
                    f" {ECART_MEILLEUR} points au-dessus de ses points actuels." if a and avec_meilleur else "")
                 + (" Phase : parties gagnées sur parties jouées et points gagnés ou perdus depuis le début de la phase,"
                    " toutes compétitions (championnat, critérium, tournois)." if a and avec_forme else "")
                 + (f" Renforts : « a joué en 3 » : équipe plus forte où il a joué ; « déjà 1× en {r['adversaire'].get('numero')} » :"
                    " fois où il a déjà joué dans l'équipe que Vaires rencontre." if a and any(x.get("dans_equipe") for x in a.get("renforts", [])) else "")
                 + _note_liste(club, donnees)
                 + (" Placé : positions occupées dans cette équipe (A/W = A quand elle reçoit, W quand elle se déplace)."
                    " A ne joue jamais Z, B jamais Y, C jamais X, D jamais W." if a and (r.get("placements") or {}).get("format") == 4
                    else " Placé : positions occupées dans cette équipe (A/X = A quand elle reçoit, X quand elle se déplace)."
                    if a and r.get("placements") else ""))
        nom_fichier = f"adversaires_{e['id'].upper()}.png"
        sorties.append((_enregistrer(img.image(), dossier, nom_fichier), f"{e['nom_court']} : prochain adversaire"))
    return sorties


# ---------------------------------------------------------------------------
# Individuels (critérium) : une image par poule où joue un joueur de Vaires
# ---------------------------------------------------------------------------

def images_adversaires_paris(adv, api, dossier, aujourdhui=None):
    """Championnat de Paris (28/11) : la prochaine journée de Paris (paris_adversaires_prochaine_journee.png) et le
    prochain adversaire de chaque équipe (paris_adversaires_V1.png...) : les joueurs que cette équipe adverse a
    déjà alignés au championnat de Paris (feuilles de la poule, nombre de rencontres), puis les autres joueurs de son
    club les mieux classés ; points, meilleur classement, forme de la phase. `adv` : adversaires.recuperer_paris ;
    `api` : adversaires.equipes_du_championnat (équipes, feuilles de la poule)."""
    from collections import Counter as Compte

    _nettoyer(dossier, "paris_adversaires_")
    auj = (aujourdhui or date.today()).isoformat()
    equipes = (api or {}).get("equipes") or []
    detail = (api or {}).get("detail") or {}
    alignes = {}  # nom de l'équipe dans l'API -> {licence: nombre de rencontres}
    for rs in ((api or {}).get("rencontres_poules") or {}).values():
        for r in rs:
            d = detail.get(r["id"])
            if not d:
                continue
            for cote in ("home", "away"):
                nom = ((d.get(f"{cote}Opponent") or r.get(f"{cote}Opponent") or {}).get("team") or {}).get("name")
                for ligne in d.get(f"{cote}SheetMatches") or []:
                    lic = (ligne.get("player") or {}).get("identifier")
                    if nom and lic:
                        alignes.setdefault(nom, Compte())[lic] += 1
    prochaines = []
    for e in equipes:
        r = next((x for x in e.get("rencontres", []) if (x.get("date") or "") >= auj and x.get("adversaire")), None)
        if r:
            prochaines.append((e, r))
    if not prochaines:
        return []
    sous_base = f"CVTT VAIRES · Championnat de Paris {adv.get('saison') or ''} · {_genere(adv)}".replace("  ", " ")
    sorties = []
    # 1. La prochaine journée de Paris (toutes les équipes)
    colonnes = colonnes_egales([Col("Équipe", 130, "g"), Col("Date", 150), Col("Adversaire", None, "g"), Col("", 86)],
                               LARGEUR - 2 * MARGE)
    lignes = [[C(e["nom_court"], gras=True, align="g", sous=e.get("division")), C(jour_fr(r["date"]), sous=r.get("heure") or ""),
               C(r["adversaire"]["libelle"], gras=True, sous=(r.get("salle") or {}).get("nom") if r["vaires_domicile"] else None),
               C(puces=[("DOM", DOM_FOND, DOM_TEXTE) if r["vaires_domicile"] else ("EXT", EXT_FOND, EXT_TEXTE)])]
              for e, r in prochaines]
    img = Rendu()
    img.titre(f"Championnat de Paris · J{min(r['journee'] for _, r in prochaines)}", sous_base)
    img.espace(10)
    img.tableau(colonnes, lignes)
    img.pied("Vendredi 20 h 30. Le détail de chaque adversaire : une image par équipe de Vaires.")
    sorties.append((_enregistrer(img.image(), dossier, "paris_adversaires_prochaine_journee.png"), "Paris · Prochaine journée"))
    # 2. Le prochain adversaire de chaque équipe
    colonnes = colonnes_egales([Col("Joueur", None, "g"), Col("Clt", 64), Col("Pts", 86), Col("Meilleur", 160),
                                Col("Phase", 150), Col("Paris", 104)], LARGEUR - 2 * MARGE)
    for e, r in prochaines:
        club = (adv.get("clubs") or {}).get(r["adversaire"]["club"]) or {}
        par_id = {j["id"]: j for j in club.get("joueurs", [])}
        deja = alignes.get(r["adversaire"]["libelle"]) or Compte()

        def ligne(j, n):
            nom_j = cel_nom(j.get("nom"), j.get("prenom"), apres="F" if j.get("sexe") == "F" else None)
            nom_j.sous = _hors_championnat(j.get("forme")) or None
            return [nom_j, C(_clt(j) or "", gras=True), C(fmt(_pts(j)) if _pts(j) else "", couleur=DOUX), _cel_meilleur(j),
                    _cel_forme(j.get("forme")), C(f"×{n}" if n else "", gras=bool(n))]
        joues = sorted((par_id[lic] for lic in deja if lic in par_id), key=lambda j: -(_pts(j) or 0))
        inconnus = sum(1 for lic in deja if lic not in par_id)
        autres = sorted((j for j in club.get("joueurs", []) if j["id"] not in deja and j.get("renouvele", True)
                         and not j.get("loisir")), key=lambda j: -(_pts(j) or 0))[:8]
        dom = r["vaires_domicile"]
        img = Rendu()
        img.titre(f"{e['nom_court']} (Paris) · J{r['journee']} · {jour_fr(r['date'])} {r.get('heure') or ''}".strip(),
                  f"{'reçoit' if dom else 'se déplace à'} {r['adversaire']['libelle']} · {e.get('division') or ''}")
        img.espace(6)
        img.section(f"Alignés au championnat de Paris par {r['adversaire']['libelle']}", "nombre de rencontres : colonne Paris")
        img.tableau(colonnes, [ligne(j, deja[j["id"]]) for j in joues]
                    or [[C("pas encore de rencontre saisie", couleur=DOUX, align="g"), C(), C(), C(), C(), C()]])
        if autres:
            img.section("Autres joueurs du club", "les mieux classés")
            img.tableau(colonnes, [ligne(j, 0) for j in autres])
        img.pied("Alignés : joueurs inscrits sur les feuilles de match de cette équipe au championnat de Paris (le format : "
                 "9, 6 ou 3 joueurs en groupes de 3). Phase : victoires / parties et points gagnés depuis le début de la phase, "
                 "toutes compétitions. Meilleur : meilleur classement (points officiels d'une phase) et l'année."
                 + (f" {inconnus} joueur(s) aligné(s) pas dans la liste du club." if inconnus else ""))
        sorties.append((_enregistrer(img.image(), dossier, f"paris_adversaires_V{e['numero']}.png"),
                        f"Paris · {e['nom_court']} : prochain adversaire"))
    return sorties


def images_indivs(donnees, dossier):
    """Une image par poule, à partager sur téléphone : les joueurs du plus fort au plus faible d'après
    les points virtuels, ceux de Vaires sur fond bleu ; sous le nom, le club puis le critérium et les
    tournois joués ; colonne « Pour <prénom> » (plus fort, à surveiller, à sa portée) quand un seul
    joueur de Vaires est dans la poule. Les titres (liste des images, visible sans mot de passe) ne
    contiennent aucun nom de joueur : la poule et sa date."""
    from . import indivs

    _nettoyer(dossier, "indivs_")
    sorties = []
    for p in donnees["poules"]:
        joueurs = indivs.par_virtuels(p["joueurs"])
        vaires = [j for j in joueurs if j.get("vaires")]
        moi = vaires[0] if len(vaires) == 1 else None
        colonnes = [Col("#", 46), Col("Joueur", None, "g"), Col("Pts", 84), Col("Virt.", 90), Col("Phase", 140)]
        if moi:
            colonnes.append(Col(f"Pour {moi.get('prenom') or moi.get('nom')}", 170))
        couleurs = {"plus fort": NEG_TEXTE, "à surveiller": ATT_TEXTE, "à sa portée": POS_TEXTE}
        lignes = []
        for i, j in enumerate(joueurs, 1):
            fond = SECTION if j.get("vaires") else None
            nom = cel_nom(j.get("nom"), j.get("prenom"), apres=j.get("cat"), gras=bool(j.get("vaires")))
            nom.sous = " · ".join(t for t in (j.get("club") or "", _hors_championnat(j.get("forme"))) if t) or None
            nom.fond = fond
            v, off = indivs.virtuels(j), indivs.officiels(j)
            phase = _cel_forme(j.get("forme"))
            phase.fond = fond
            ligne = [C(i, couleur=DOUX, fond=fond), nom, C(fmt(off) if off is not None else "", couleur=DOUX, fond=fond),
                     C(fmt(round(v)) if v is not None else "—", gras=True, fond=fond), phase]
            if moi:
                n = None if j is moi else indivs.niveau(j, moi)
                ligne.append(C(n or ("Vaires" if j is moi else ""), couleur=couleurs.get(n, DOUX), gras=bool(n), fond=fond))
            lignes.append(ligne)
        quand = jour_fr(p["date"]) if p.get("date") else "date à préciser"
        titre = f"{p['titre']} · {quand}"
        sous = " · ".join(t for t in (p.get("competition"), p.get("horaire"), p.get("lieu")) if t)
        pied = ("Classés par points virtuels : points officiels + points gagnés ou perdus depuis le début de la phase, "
                "toutes compétitions. Phase : parties gagnées sur parties jouées, et points de la phase. Sous le nom : "
                "le club, puis le critérium et les tournois joués. Fond bleu : Vaires."
                + (" Plus fort : au moins 50 points virtuels de plus ; à surveiller : à moins de 50 points, ou plus faible "
                   "mais à +30 points sur la phase." if moi else ""))
        public = (donnees.get("publics") or {}).get(p.get("public"), "")
        sorties += _tableau_pagine(dossier, f"indivs_{p['id']}", titre, sous,
                                   colonnes_egales(colonnes, LARGEUR - 2 * MARGE), lignes, pied,
                                   f"{public} · {titre}" if public else titre)
    return sorties


# ---------------------------------------------------------------------------
# Progression des joueurs : une image par équipe, une petite courbe par joueur
# ---------------------------------------------------------------------------

COURBE = "#2a78d6"   # trait des courbes (bleu de la page)
GRILLE = "#e3e6eb"   # ligne du niveau de départ
PANNEAU_H = 240      # hauteur d'un joueur (nom, chiffres, courbe)


def _nom_equipe(code):
    m = re.fullmatch(r"V(\d+)( F)?", code or "")
    return f"Vaires {m[1]}{' F' if m[2] else ''}" if m else "Autres joueurs"


def _panneaux(rendu, joueurs, depuis):
    """Petits multiples : deux joueurs par rangée ; chacun sa courbe (points virtuels par semaine,
    échelle propre au joueur, au moins 40 points de haut), son niveau de départ en trait fin, ses
    chiffres en clair (points au départ et aujourd'hui, matchs, perfs, contres, progression)."""
    colonnes, ecart = 2, 16
    larg = (rendu.largeur - 2 * MARGE - ecart * (colonnes - 1)) / colonnes
    rangs = (len(joueurs) + colonnes - 1) // colonnes
    h = rangs * (PANNEAU_H + ecart)

    def dessiner(d, img, y0):
        for k, j in enumerate(joueurs):
            x, y = MARGE + (k % colonnes) * (larg + ecart), y0 + (k // colonnes) * (PANNEAU_H + ecart)
            d.rounded_rectangle([x * S, y * S, (x + larg) * S, (y + PANNEAU_H) * S], radius=10 * S, fill=ZEBRE)
            total = j["total"]
            couleur = POS_TEXTE if round(total) > 0 else NEG_TEXTE if round(total) < 0 else NOIR
            delta = signe(round(total)) if round(total) else "±0"
            ld = largeur_texte(delta, 30, True)
            nom, taille = ajuster(f"{j.get('nom') or ''} {j.get('prenom') or ''}".strip(), larg - 36 - ld, 23, True,
                                  nom_alternatives(j.get("nom"), j.get("prenom"))[1])
            d.text(((x + 12) * S, (y + 10) * S), nom, font=police(taille, True), fill=NOIR)
            d.text(((x + larg - 12 - ld) * S, (y + 6) * S), delta, font=police(30, True), fill=couleur)
            serie = j["serie"]
            infos = f"{fmt(round(serie[0]))} {depuis} → {fmt(round(serie[-1]))} aujourd'hui"
            t, tl = ajuster(infos, larg - 24, 16)
            d.text(((x + 12) * S, (y + 42) * S), t, font=police(tl), fill=DOUX)
            # Matchs, perfs (victoires contre plus de points) et contres (défaites contre moins de points)
            m, pf, ct = j["v"] + j["d"], j.get("nb_perfs", 0), j.get("nb_contres", 0)
            morceaux = [(f"{m} match{'s' if m > 1 else ''}", NOIR, False), (" · ", DOUX, False),
                        (f"{pf} perf{'s' if pf > 1 else ''}", POS_TEXTE if pf else DOUX, bool(pf)), (" · ", DOUX, False),
                        (f"{ct} contre{'s' if ct > 1 else ''}", NEG_TEXTE if ct else DOUX, bool(ct))]
            cx = x + 12
            for texte, couleur, gras in morceaux:
                d.text((cx * S, (y + 63) * S), texte, font=police(17, gras), fill=couleur)
                cx += largeur_texte(texte, 17, gras)
            # Courbe
            gx, gy, gl, gh = x + 16, y + 100, larg - 40, PANNEAU_H - 116
            bas, haut = min(serie), max(serie)
            if haut - bas < 40:
                milieu = (haut + bas) / 2
                bas, haut = milieu - 20, milieu + 20
            px = lambda i: gx + (i / max(1, len(serie) - 1)) * gl
            py = lambda v: gy + (haut - v) / (haut - bas) * gh
            d.line([gx * S, py(serie[0]) * S, (gx + gl) * S, py(serie[0]) * S], fill=GRILLE, width=2 * S)
            d.line([(px(i) * S, py(v) * S) for i, v in enumerate(serie)], fill=COURBE, width=3 * S, joint="curve")
            for i in range(1, len(serie)):  # semaines avec une perf (▲ au-dessus) ou une contre (▼ en dessous)
                cx, cy = px(i), py(serie[i])
                if (j.get("perfs") or [0] * len(serie))[i]:
                    d.polygon([(cx * S, (cy - 16) * S), ((cx + 6) * S, (cy - 6) * S), ((cx - 6) * S, (cy - 6) * S)], fill=POS_TEXTE)
                if (j.get("contres") or [0] * len(serie))[i]:
                    d.polygon([(cx * S, (cy + 16) * S), ((cx + 6) * S, (cy + 6) * S), ((cx - 6) * S, (cy + 6) * S)], fill=NEG_TEXTE)
            fx, fy = px(len(serie) - 1), py(serie[-1])
            r = 6
            d.ellipse([(fx - r - 2) * S, (fy - r - 2) * S, (fx + r + 2) * S, (fy + r + 2) * S], fill=ZEBRE)
            d.ellipse([(fx - r) * S, (fy - r) * S, (fx + r) * S, (fy + r) * S], fill=COURBE)
    rendu.elements.append((h, dessiner))


def images_progression(donnees, dossier):
    """Une image par équipe de Vaires (et une pour les joueurs sans équipe cette phase) : la courbe de
    chaque joueur qui a joué, du mieux classé au moins bien classé. Titres sans nom de joueur. Championnat de Paris
    (28/11) : une image par équipe de Paris (ses 9, 6 ou 3 joueurs : équipe de Paris la plus jouée), paris_progression_V1.png..."""
    _nettoyer(dossier, "progression_")
    _nettoyer(dossier, "paris_progression_")
    semaines = donnees.get("semaines") or []
    if not semaines:
        return []
    d0 = date.fromisoformat(donnees["debut_saison"]) if donnees.get("debut_saison") else date.fromisoformat(semaines[1])
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    depart = f"{'1er' if d0.day == 1 else d0.day} {mois[d0.month - 1]}"
    depart_court = f"{d0:%d/%m}"
    equipes = {}
    for j in donnees["joueurs"]:
        equipes.setdefault(j.get("equipe") or "", []).append(j)
    ordre = sorted(equipes, key=lambda e: (e == "", " F" in e, int(re.sub(r"\D", "", e) or 0)))
    sorties = []
    for code in ordre:
        joueurs = sorted((j for j in equipes[code] if j["v"] + j["d"]), key=lambda j: -j["serie"][-1])
        sans = [j for j in equipes[code] if not j["v"] + j["d"]]
        if not joueurs:
            continue
        nom = _nom_equipe(code)
        r = Rendu()
        r.titre(f"Progression · {nom}",
                f"Points virtuels (estimation) semaine après semaine depuis le {depart} (toutes compétitions) · {_genere(donnees)}")
        r.espace(12)
        _panneaux(r, joueurs, f"au {depart_court}")
        r.pied(f"Chiffre en couleur : points gagnés ou perdus depuis le {depart}, toutes compétitions (en janvier, la "
               "courbe continue avec les nouveaux points officiels). Trait fin : niveau de départ. Triangle vert : semaine avec une perf (victoire contre un joueur qui a "
               "plus de points) ; rouge : avec une contre (défaite contre un joueur qui en a moins). Une courbe qui descend "
               "sans contre : défaites contre plus fort. Chaque courbe a sa propre échelle (au moins 40 points de haut)."
               + (" Sans partie cette phase : " + ", ".join(f"{x.get('nom') or ''} {x.get('prenom') or ''}".strip() for x in sans) + "."
                  if sans else ""))
        fichier = f"progression_{code.replace(' ', '') or 'autres'}.png"
        sorties.append((_enregistrer(r.image(), dossier, fichier), f"Progression · {nom}"))
    # Championnat de Paris : les joueurs de chaque équipe de Paris (même courbe, toutes compétitions)
    paris = {}
    for j in donnees["joueurs"]:
        if j.get("equipe_paris"):
            paris.setdefault(j["equipe_paris"], []).append(j)
    for code in sorted(paris, key=lambda e: int(re.sub(r"\D", "", e) or 0)):
        joueurs = sorted((j for j in paris[code] if j["v"] + j["d"]), key=lambda j: -j["serie"][-1])
        if not joueurs:
            continue
        nom = _nom_equipe(code)
        r = Rendu()
        r.titre(f"Progression · {nom} (Paris)",
                f"Championnat de Paris · {len(joueurs)} joueurs · points virtuels (estimation) semaine après semaine depuis le "
                f"{depart} (toutes compétitions) · {_genere(donnees)}")
        r.espace(12)
        _panneaux(r, joueurs, f"au {depart_court}")
        r.pied(f"Les joueurs qui ont joué dans {nom} au championnat de Paris (l'équipe de Paris où ils ont le plus joué). "
               f"Chiffre en couleur : points gagnés ou perdus depuis le {depart}, toutes compétitions. Triangle vert : semaine "
               "avec une perf ; rouge : avec une contre. Chaque courbe a sa propre échelle (au moins 40 points de haut).")
        sorties.append((_enregistrer(r.image(), dossier, f"paris_progression_{code}.png"), f"Paris · Progression · {nom}"))
    return sorties


# ---------------------------------------------------------------------------
# Pré-régionale (06/12/2026) : le niveau des équipes qu'on retrouvera en phase 2, une ligne par équipe
# ---------------------------------------------------------------------------

STATUTS_PR = {"monte": ("Monte", POS_FOND, POS_TEXTE), "maintien": ("Maintien", PUCE_FOND, NOIR),
              "indecis": ("Indécis", "#fff4d6", ATT_TEXTE), "descend": ("Descend", NEG_FOND, NEG_TEXTE)}
VAIRES_FOND = "#fff1b8"
DIVISIONS_PR = {"PR": ("#dbe8fb", "#1f4f9c"), "D1": ("#8e44ad", "#ffffff")}  # 06/12/2026 : la division repérée d'un coup d'œil


def image_preregionale(donnees, dossier):
    """Images pour téléphone de l'onglet « Pré-régionale » de la page Clubs du 77 (preregionale.niveau) : les équipes de
    pré-régionale de la phase 1 et celles de D1 qui devraient monter, de la plus forte à la moins forte ; moyenne et
    classements de la composition type (les 4 joueurs les plus alignés), statut à la fin de la phase. Deux images : en
    points mensuels, et en points virtuels (06/12/2026 : le classement officiel de la phase 2 sera le dernier
    classement virtuel de la phase 1). Nommées « _V1 » : elles sont aussi dans les images de Vaires 1."""
    _nettoyer(dossier, "preregionale_")
    lignes_niveau = ((donnees.get("preregionale") or {}).get("niveau")) or []
    if not lignes_niveau:
        return []
    sorties = [_image_niveau_pr(lignes_niveau, donnees, dossier, virtuel=False)]
    if any(l.get("moy_virt") is not None for l in lignes_niveau):
        sorties.append(_image_niveau_pr(lignes_niveau, donnees, dossier, virtuel=True))
    return sorties


def _image_niveau_pr(lignes_niveau, donnees, dossier, virtuel):
    moy, clts = ("moy_virt", "clts_virt") if virtuel else ("moy", "clts")
    ordre = sorted(lignes_niveau, key=lambda l: (l.get(moy) is None, -(l.get(moy) or 0), l["nom"]))
    colonnes = colonnes_egales([Col("#", 58), Col("Équipe", None, "g"), Col("", 76), Col("Moy.", 104), Col("Classements", 226), Col("Statut", 160)],
                               LARGEUR - 2 * MARGE)
    lignes = []
    for rang, l in enumerate(ordre, 1):  # rang de l'équipe dans la liste (06/12/2026 : « Vaires 1 serait 31e »)
        fond = VAIRES_FOND if l.get("vaires") else None
        texte, pf, pc = STATUTS_PR.get(l.get("statut"), ("—", None, DOUX))
        df, dc = DIVISIONS_PR.get(l["niveau"], (PUCE_FOND, DOUX))
        lignes.append([C(rang, fond=fond, couleur=DOUX, gras=bool(l.get("vaires"))), C(l.get("court") or l["nom"], fond=fond, gras=True, align="g"),
                       C(puces=[(l["niveau"], df, dc)], fond=fond, taille_puces=19),
                       C(fmt(l.get(moy)), fond=fond, gras=True), C("-".join(str(x) for x in l.get(clts) or []) or "—", fond=fond),
                       C(puces=[(texte, pf, pc)], fond=fond, taille_puces=19) if pf else C(texte, fond=fond, couleur=pc)])
    img = Rendu()
    if virtuel:
        img.titre("Pré-régionale · phase 2 · virtuels", f"Le niveau en points virtuels (classement de la phase 2) · {_genere(donnees)}")
    else:
        img.titre("Pré-régionale · phase 2", f"Le niveau des équipes · {_genere(donnees)}")
    img.espace(6)
    img.tableau(colonnes, lignes)
    img.pied(f"Moy. et classements : les 4 joueurs les plus alignés, en points {'virtuels' if virtuel else 'mensuels'}. "
             "PR de la phase 1 et D1 qui devraient monter ; Monte (PR) : en R3 si la ligue le décide.")
    nom, titre = (("preregionale_virtuel_V1.png", "Pré-régionale : le niveau en points virtuels") if virtuel
                  else ("preregionale_V1.png", "Pré-régionale : le niveau en phase 2"))
    return (_enregistrer(img.image(), dossier, nom), titre)


# ---------------------------------------------------------------------------
# Montées et descentes de tous les clubs du 77 (06/12/2026) : la division de chaque équipe, colorée selon son devenir
# ---------------------------------------------------------------------------

DEVENIRS_COULEURS = {"monte": ("#1e9e4a", "#ffffff"), "bien_parti": ("#9fdcaf", "#0b3d1c"), "peut_monter": ("#dcf3b8", "#2d4a0c"),
                     "ouvert": (("#dcf3b8", "#ffa94d"), "#3a2a00"), "maintien": ("#ffe066", "#4a3b00"),
                     "risque": ("#ffa94d", "#4a2500"), "relegable": ("#ff8787", "#5c0a0a"), "descend": ("#e03131", "#ffffff"), "inconnu": ("#e9ecef", DOUX)}
LEGENDE_DEVENIRS = [("monte", "Sûr de monter"), ("bien_parti", "En tête"), ("peut_monter", "Peut monter"),
                    ("ouvert", "Monter ou descendre"), ("maintien", "Maintien assuré"), ("risque", "Maintien pas sûr"),
                    ("relegable", "7e ou 8e : descend sauf maintien (ligue)"), ("descend", "Sûr de descendre")]


def _clubs_montees(donnees, feminin):
    """[(club, {numéro: équipe})] des clubs qui ont des équipes (masculines ou féminines), la meilleure division d'abord."""
    from .departement import rang_niveau
    res = []
    for c in donnees.get("clubs", []):
        eqs = {e["numero"]: e for e in c.get("equipes", []) if bool(e.get("feminin")) == feminin and e.get("numero")}
        if eqs:
            res.append((c, eqs))
    return sorted(res, key=lambda x: (min(rang_niveau(e.get("niveau") or "") for e in x[1].values()), -len(x[1]), x[0]["nom"]))


def _case_devenir(d, x, y, w, h, devenir):
    fond, _ = DEVENIRS_COULEURS.get(devenir, DEVENIRS_COULEURS["inconnu"])
    if isinstance(fond, tuple):  # peut monter ou descendre : deux couleurs en diagonale
        d.polygon([(x * S, y * S), ((x + w) * S, y * S), (x * S, (y + h) * S)], fill=fond[0])
        d.polygon([((x + w) * S, y * S), ((x + w) * S, (y + h) * S), (x * S, (y + h) * S)], fill=fond[1])
    else:
        d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=fond)


def _dessin_montees(clubs, donnees, feminin):
    nb = max(max(eqs) for _, eqs in clubs)
    nom_l = 236 if nb > 4 else 360
    case = min(110, (LARGEUR - 2 * MARGE - nom_l) / nb)
    h_ligne, h_tete = 38, 34
    img = Rendu()
    img.titre("Clubs du 77 · montées et descentes" + (" · femmes" if feminin else ""),
              f"Ce qui attend chaque équipe à la fin de la phase · {_genere(donnees)}")

    # Légende : une case colorée par devenir
    legende = [(k, t) for k, t in LEGENDE_DEVENIRS]
    lignes_leg, ligne, x = [], [], MARGE
    for k, t in legende:
        w = 30 + largeur_texte(t, 17) + 18
        if x + w > LARGEUR - MARGE and ligne:
            lignes_leg.append(ligne)
            ligne, x = [], MARGE
        ligne.append((k, t, x))
        x += w
    lignes_leg.append(ligne)

    def dessiner_legende(d, im, y):
        for i, l in enumerate(lignes_leg):
            for k, t, x0 in l:
                yy = y + 8 + i * 28
                _case_devenir(d, x0, yy, 22, 18, k)
                d.rectangle([x0 * S, yy * S, (x0 + 22) * S, (yy + 18) * S], outline=BORD, width=S)
                d.text(((x0 + 28) * S, (yy - 1) * S), t, font=police(17), fill=NOIR)
    img.elements.append((14 + 28 * len(lignes_leg), dessiner_legende))

    def dessiner_grille(d, im, y):
        x0 = MARGE
        d.rectangle([x0 * S, y * S, (x0 + nom_l + case * nb) * S, (y + h_tete) * S], fill=ENTETE)
        _texte_aligne(d, "Club", TAILLE_ENTETE, True, x0, nom_l, y + 7, "g", NOIR)
        for n in range(1, nb + 1):
            t, tl = ajuster(str(n), case - 2, TAILLE_ENTETE, True)
            _texte_aligne(d, t, tl, True, x0 + nom_l + (n - 1) * case, case, y + 7, "c", NOIR)
        yy = y + h_tete
        for i, (c, eqs) in enumerate(clubs):
            fond_nom = VAIRES_FOND if c.get("vaires") else (ZEBRE if i % 2 else None)
            if fond_nom:
                d.rectangle([x0 * S, yy * S, (x0 + nom_l) * S, (yy + h_ligne) * S], fill=fond_nom)
            t, tl = ajuster(c.get("court") or c["nom"], nom_l - 12, 19, True)
            _texte_aligne(d, t, tl, True, x0, nom_l, yy + (h_ligne - tl * 1.15) / 2, "g", NOIR)
            for n in range(1, nb + 1):
                x = x0 + nom_l + (n - 1) * case
                e = eqs.get(n)
                if e:
                    _case_devenir(d, x + 1, yy + 1, case - 2, h_ligne - 2, e.get("devenir") or "inconnu")
                    _, couleur = DEVENIRS_COULEURS.get(e.get("devenir") or "inconnu", DEVENIRS_COULEURS["inconnu"])
                    t, tl = ajuster(e.get("niveau") or "?", case - 4, 18, True)
                    _texte_aligne(d, t, tl, True, x, case, yy + (h_ligne - tl * 1.15) / 2, "c", couleur)
            d.line([x0 * S, (yy + h_ligne) * S, (x0 + nom_l + case * nb) * S, (yy + h_ligne) * S], fill=BORD, width=S)
            yy += h_ligne
        for n in range(nb + 1):  # traits verticaux entre les équipes
            x = x0 + nom_l + n * case
            d.line([x * S, (y + h_tete) * S, x * S, yy * S], fill=BORD, width=S)
    img.elements.append((h_tete + h_ligne * len(clubs) + 4, dessiner_grille))
    img.pied("Chaque case : la division de l'équipe n° 1, 2, 3… du club. D'après le classement du moment et les points encore "
             "possibles ; comité 77 : 1er monte, dernier descend ; régionale : 7e et 8e descendent ; estimation en nationale.")
    return img.image()


def image_montees(donnees, dossier):
    """Images pour téléphone du tableau des montées et descentes de tous les clubs du 77 (montees.py) : une pour les
    équipes masculines (jusqu'à 21 équipes par club : elles tiennent sur la largeur), une pour les équipes féminines."""
    _nettoyer(dossier, "montees_")
    if not donnees.get("montees"):
        return []
    sorties = []
    for feminin, nom, titre in ((False, "montees_77.png", "Clubs du 77 : montées et descentes"),
                                (True, "montees_77_femmes.png", "Clubs du 77 : montées et descentes des équipes féminines")):
        clubs = _clubs_montees(donnees, feminin)
        if clubs:
            sorties.append((_enregistrer(_dessin_montees(clubs, donnees, feminin), dossier, nom), titre))
    return sorties


# ---------------------------------------------------------------------------
# R3 : descentes du 77 et montée de Vaires 4 en D1 (12/12/2026, suivi_r3.py)
# ---------------------------------------------------------------------------

STATUTS_R3 = {"descend": ("Descend en PR", "#e03131", "#ffffff"), "en_jeu": ("En jeu", "#ffa94d", "#4a2500"),
              "sauvee": ("Sauvée", "#ffe066", "#4a3b00"), "monte": ("Monte en R2", "#1e9e4a", "#ffffff")}
VERDICTS_R3 = {"monte": ("#1e9e4a", "#ffffff"), "non": ("#e03131", "#ffffff"), "attente": ("#ffa94d", "#2b1600"),
               "reserve": ("#9fdcaf", "#0b3d1c")}


def _encadre(r, texte, fond, couleur, taille=22):
    """Paragraphe sur fond de couleur, toute la largeur (verdict)."""
    lignes = couper(texte, r.largeur - 4 * MARGE, taille, True)
    h = 24 + len(lignes) * (taille + 8)

    def dessiner(d, img, y):
        d.rounded_rectangle([MARGE * S, (y + 6) * S, (r.largeur - MARGE) * S, (y + h - 4) * S], radius=10 * S, fill=fond)
        for i, ligne in enumerate(lignes):
            d.text((2 * MARGE * S, (y + 16 + i * (taille + 8)) * S), ligne, font=police(taille, True), fill=couleur)
    r.elements.append((h, dessiner))


def _ajustement_ligue(r, lg, donnees, largeur):
    """Section « Ajustement de la ligue » : équipes d'Île-de-France en bas de N3, ce que fait la ligue en R3 selon leur
    nombre, 6es et 7es de R3 classés entre poules (suivi_r3.ajustement)."""
    from .suivi_r3 import POULES_N3, POULES_R3, effet, rang_texte
    r.espace(6)
    r.section("Ajustement de la ligue : descentes de N3 en PN",
              f"{lg['n3_poules']}/{POULES_N3} poules de N3, {lg['r3_poules']}/{POULES_R3} de R3 lues")
    a, b = lg["n_min"], lg["n_max"]
    if lg["n3_complet"]:
        r.texte(f"Équipes d'Île-de-France 7es ou 8es de N3 (elles descendent en PN) : {lg['n3_sures']} sûre{'s' if lg['n3_sures'] > 1 else ''}"
                + (f", {lg['n3_en_jeu']} en jeu" if lg["n3_en_jeu"] else "") + f" : {a if a == b else f'{a} à {b}'} descente"
                + ("s" if b > 1 else "") + " de N3 en PN.", 19, NOIR, True)
    else:
        r.texte(f"N3 : {lg['n3_poules']} poules sur {POULES_N3} lues, le nombre de descentes d'Île-de-France en PN n'est pas encore "
                "connu : voici les 9 cas possibles.", 19, NOIR, True)
    bas = [x for x in lg["idf"] if x["statut"] in ("descend", "en_jeu")]
    if bas:
        cols = colonnes_egales([Col("N3", 70), Col("Équipe (Île-de-France)", None, "g"), Col("Rang", 80), Col("Pts", 70), Col("J", 56),
                                Col("Devenir", 200)], largeur)
        r.tableau(cols, [[C(x["poule"]), C(x["court"], gras=True, align="g"), C(rang_texte(x["rang"])), C(x["points"]), C(x["joues"]),
                          C("Descend en PN" if x["statut"] == "descend" else "En jeu", *STATUTS_R3[x["statut"]][1:], True)] for x in bas])
        for x in bas:
            if x["conditions"]:
                r.texte(f"{x['court']} : " + " · ".join(f"{mot} : {phrase}" for mot, phrase in x["conditions"]), 17, NOIR)
    seuil = next((v.get("seuil") for v in donnees["verdicts"] if v.get("rang") == 2), None)
    nom = next((v["equipe"] for v in donnees["verdicts"] if v.get("rang") == 2), None)
    cols = [Col("N3 → PN", 110), Col("Ce que fait la ligue en R3", None, "g"), Col("Descentes\ndu 77", 120)]
    if seuil is not None:
        cols.append(Col(nom or "Vaires", 150))
    cols = colonnes_egales(cols, largeur)
    lignes = []
    for n in range(0, 9):
        sc = lg["scenarios"][n]
        possible = a is not None and a <= n <= b
        fond = SECTION if possible else None
        m = f"{sc['m_min']}" if sc["m_min"] == sc["m_max"] else f"{sc['m_min']} à {sc['m_max']}"
        ligne = [C(n, fond, gras=possible), C(effet(n, sc), fond, NOIR if possible else DOUX, possible, align="g"), C(m, fond, gras=possible)]
        if seuil is not None:
            ok = sc["m_max"] <= seuil
            non = sc["m_min"] > seuil
            ligne.append(C("monte" if ok else "ne monte pas" if non else "selon la R3", POS_FOND if ok else NEG_FOND if non else None,
                           POS_TEXTE if ok else NEG_TEXTE if non else None, possible))
        lignes.append(ligne)
    r.espace(4)
    r.tableau(cols, lignes)
    cols = colonnes_egales([Col("#", 56), Col("Équipe", None, "g"), Col("R3", 70), Col("Pts", 70), Col("Quot.", 100)], largeur)
    ligne = lambda x: [C(x["place"]), C(x["court"], NEG_FOND if x["dans_le_77"] else None, gras=x["dans_le_77"], align="g"),
                       C(x["poule"]), C(x["pts_inter"]), C(fmt(x["quotient"], 3) if x["quotient"] is not None else "—")]
    provisoire = "" if lg["r3_fini"] else " (provisoire : des poules de R3 ne sont pas finies)"
    if lg["sixiemes"]:
        r.espace(4)
        r.section("6es de R3 : les moins bons d'abord", "descendent aussi avec 5 descentes de N3 ou plus" + provisoire)
        r.tableau(cols, [ligne(x) for x in lg["sixiemes"][:6]])
    if lg["septiemes"]:
        r.espace(4)
        r.section("7es de R3 : les meilleurs d'abord", "maintenus avec 3 descentes de N3 ou moins" + provisoire)
        r.tableau(cols, [ligne(x) for x in lg["septiemes"][:5]])


def image_r3(donnees, dossier):
    """r3_montee_d1.png : verdict pour l'équipe de Vaires 1re ou 2e de D2, équipes du 77 en R3 (descend, en jeu, sauvée),
    poules de R3 encore en jeu (classement, rencontres qui restent, ce qu'il faut à chaque équipe), classement des 2es."""
    from .suivi_r3 import court, rang_texte
    _nettoyer(dossier, "r3_")
    if not donnees.get("r3"):
        return []
    largeur = LARGEUR - 2 * MARGE
    r = Rendu()
    noms = ", ".join(v["equipe"] for v in donnees["verdicts"])
    titre = "R3 : descentes du 77" + (f" et montée de {noms}" if noms else "")
    r.titre(titre, f"Phase {donnees['phase']} {donnees['saison']} · {_genere(donnees)} · en R3, le 7e et le 8e descendent en PR")
    for v in donnees["verdicts"]:
        fond, couleur = VERDICTS_R3[v["etat"]]
        _encadre(r, v["texte"], fond, couleur)

    sures, jeu = donnees["sures"], donnees["en_jeu"]
    r.section("Équipes du 77 en R3", f"{len(sures)} descente{'s' if len(sures) > 1 else ''} sûre{'s' if len(sures) > 1 else ''}, "
                                    f"{len(jeu)} en jeu")
    cols = colonnes_egales([Col("Poule", 84), Col("Équipe", None, "g"), Col("Rang", 80), Col("Pts", 70), Col("J", 56),
                            Col("Devenir", 230)], largeur)
    lignes = []
    for p in donnees["r3"]:
        for e in p["equipes"]:
            if e["statut"]:
                lib, fond, couleur = STATUTS_R3[e["statut"]]
                lignes.append((e["statut"] != "en_jeu", [C(p["nom"]), C(e["court"], gras=True, align="g"), C(rang_texte(e["rang"])),
                                                         C(e["points"]), C(e["joues"]), C(lib, fond, couleur, True)]))
    r.tableau(cols, [x for _, x in sorted(lignes, key=lambda x: x[0])])

    lg = donnees.get("ligue")
    if lg:
        _ajustement_ligue(r, lg, donnees, largeur)

    cols = colonnes_egales([Col("#", 56), Col("Équipe", None, "g"), Col("Pts", 70), Col("J", 56), Col("PG-PP", 116),
                            Col("Devenir", 200)], largeur)
    for p in donnees["r3"]:
        if not p["en_jeu"]:
            continue
        reste = p.get("restes") or []
        r.espace(6)
        r.section(f"R3 · poule {p['nom']}", f"{len(reste)} rencontre{'s' if len(reste) > 1 else ''} sans résultat" if reste else None)
        r.tableau(cols, [[C(rang_texte(e["rang"])), C(e["court"], gras=e["dans_le_77"], align="g"), C(e["points"]), C(e["joues"]),
                          C(f"{e['pg']}-{e['pp']}" if e.get("pg") is not None else "—"),
                          C(STATUTS_R3[e["statut"]][0], *STATUTS_R3[e["statut"]][1:], True) if e["statut"] else C("")]
                         for e in p["equipes"]])
        if reste:
            r.texte("Sans résultat : " + " · ".join(f"{court(x['dom'])} – {court(x['ext'])}" for x in reste), 18, NOIR)
        if p.get("derniers"):
            jour = date.fromisoformat(p["date_derniers"]).strftime("%d/%m") if p.get("date_derniers") else ""
            r.texte(f"Résultats du {jour} : " + " · ".join(f"{court(x['dom'])} {x['score'][0]}-{x['score'][1]} {court(x['ext'])}"
                                                         for x in p["derniers"]), 17)
        for e in p["equipes"]:
            if e["conditions"]:
                r.texte(f"{e['court']} : " + " · ".join(f"{mot} : {phrase}" for mot, phrase in e["conditions"]), 19, NOIR, True)

    if donnees["deuxiemes"]:
        r.espace(6)
        r.section("Classement des 2es de D2", "points, puis quotient des points-parties")
        cols = colonnes_egales([Col("#", 56), Col("Équipe", None, "g"), Col("Poule", 84), Col("Pts", 70), Col("PG-PP", 116),
                                Col("Quot.", 90), Col("Monte si le 77\na au plus", 200)], largeur)
        def seuil(x):
            if x["seuil"] < 0:
                return C("ne monte pas", NEG_FOND, NEG_TEXTE)
            return C(f"{x['seuil']} descente{'s' if x['seuil'] > 1 else ''}" if x["seuil"] else "aucune descente",
                     POS_FOND if x["seuil"] >= len(sures) else None, POS_TEXTE if x["seuil"] >= len(sures) else None)
        r.tableau(cols, [[C(x["place"]), C(x["court"], gras=x["vaires"], align="g"), C(x["poule"]), C(x["points"]),
                          C(f"{x['pg']}-{x['pp']}"), C(fmt(x["pg"] / x["pp"], 3) if x.get("pp") else "—"), seuil(x)]
                         for x in donnees["deuxiemes"]])

    nb = donnees.get("nb_poules") or {}
    r.pied(f"Pourquoi : le comité 77 envoie 4 équipes de PR en R3 et garde la même taille à chaque division ({nb.get('PR', '?')} poules "
           f"de PR, {nb.get('D1', '?')} de D1, {nb.get('D2', '?')} de D2). Chaque descente du 77 de R3 prend une place en D1 : le 1er "
           f"de chaque poule de D2 monte, et les meilleurs 2es seulement s'il reste des places (4 − descentes : aucune dès 4). "
           "Les fins de poule possibles sont toutes essayées (victoire, nul ou défaite), égalités départagées par les rencontres "
           "entre les équipes à égalité ; « à départager » : il faudrait le score exact d'une rencontre ou les manches. Réserve : en fin "
           "de phase, la ligue ajuste toutes ses divisions selon le nombre d'équipes d'Île-de-France qui descendent de N3 en PN : 4, rien "
           "ne change ; 3 ou moins, de 1 à 4 des meilleurs 7es de R3 sont maintenus ; 5 ou plus, de 1 à 4 des moins bons 6es "
           "de R3 descendent aussi (classement entre poules : points, puis quotient des points-parties).")
    return [(_enregistrer(r.image(), dossier, "r3_montee_d1.png"), titre)]


# ---------------------------------------------------------------------------
# Doubles (12/12/2026) : meilleures paires, meilleurs joueurs de double, bilan de chaque équipe (doubles.py)
# ---------------------------------------------------------------------------

def _pct_cellule(pct):
    if pct is None:
        return C("—")
    if pct >= 60:
        return C(f"{pct} %", POS_FOND, POS_TEXTE, True)
    if pct <= 40:
        return C(f"{pct} %", NEG_FOND, NEG_TEXTE, True)
    return C(f"{pct} %", gras=True)


def images_doubles(donnees, dossier):
    """doubles_paires.png, doubles_joueurs.png, doubles_equipes.png : toute la saison, championnat de France (hommes et
    femmes) et des jeunes. Noms : le prénom (et de quoi distinguer deux prénoms pareils, comme le récapitulatif)."""
    from .doubles import MIN_JOUEUR, MIN_PAIRE
    from .recap import noms_affiches
    _nettoyer(dossier, "doubles_")
    st = donnees.get("stats") or {}
    if not (st.get("total") or {}).get("j"):
        return []
    joueurs = donnees["joueurs"]
    noms = noms_affiches([{"licence": lic, "nom": j["nom"], "prenom": j["prenom"]} for lic, j in joueurs.items()])
    libelles = donnees.get("libelles") or {}
    court = lambda cle: (libelles.get(cle) or [cle, cle])[1]
    t = st["total"]
    from .doubles import texte_championnats
    champs = texte_championnats(donnees.get("championnats") or ["france"])
    sous = f"Saison {donnees['saison']} · {champs} · {t['j']} doubles, {t['v']} gagnés ({t['pct']} %) · {_genere(donnees)}"
    sorties = []

    # Paires : toutes (12/12/2026 : « tous les doubles n'apparaissent pas ») ; classées celles d'au moins MIN_PAIRE doubles
    # ensemble, les autres à la suite, sans rang
    if st["paires"]:
        r = Rendu()
        r.titre("Doubles · meilleures paires", sous)
        cols = colonnes_egales([Col("#", 50), Col("Paire", None, "g"), Col("Équipe", 120), Col("J", 56), Col("V-D", 82),
                                Col("%V", 96), Col("Manches", 120)], LARGEUR - 2 * MARGE)
        def ligne_paire(p, rang):
            a, b = (noms.get(x, "?") for x in p["joueurs"])
            return [C(rang), C(f"{a} / {b}", gras=rang != "", align="g"), C(", ".join(court(c) for c in p["equipes"][:2])), C(p["j"]),
                    C(f"{p['v']}-{p['d']}"), _pct_cellule(p["pct"]), C(f"{p['manches'][0]}-{p['manches'][1]}")]
        classees = [p for p in st["paires"] if p["j"] >= MIN_PAIRE]
        autres = [p for p in st["paires"] if p["j"] < MIN_PAIRE]
        if classees:
            r.tableau(cols, [ligne_paire(p, i) for i, p in enumerate(classees, 1)])
        if autres:
            r.espace(8)
            r.section("Un seul double ensemble" if MIN_PAIRE == 2 else f"Moins de {MIN_PAIRE} doubles ensemble", f"{len(autres)} paires")
            r.tableau(cols, [ligne_paire(p, "") for p in autres])
        r.pied(f"Toutes les paires de la saison. Classement : celles qui ont joué au moins {MIN_PAIRE} doubles ensemble, au "
               "pourcentage de victoires, puis aux victoires et à la différence de manches ; les autres à la suite, dans le même ordre.")
        sorties.append((_enregistrer(r.image(), dossier, "doubles_paires.png"), "Doubles · meilleures paires"))

    # Joueurs : tous ; classés ceux d'au moins MIN_JOUEUR doubles, les autres à la suite
    if st["joueurs"]:
        r = Rendu()
        r.titre("Doubles · meilleurs joueurs", sous)
        cols = colonnes_egales([Col("#", 50), Col("Joueur", None, "g"), Col("Équipe", 120), Col("J", 56), Col("V-D", 82),
                                Col("%V", 96), Col("Part.", 74), Col("Meilleur partenaire", 230, "g")], LARGEUR - 2 * MARGE)
        ligne_joueur = lambda j, rang: [C(rang), C(noms.get(j["licence"], "?"), gras=rang != "", align="g"),
                                        C(", ".join(court(c) for c in j["equipes"][:2])), C(j["j"]), C(f"{j['v']}-{j['d']}"),
                                        _pct_cellule(j["pct"]), C(j["partenaires"]), C(noms.get(j["meilleur_partenaire"], "—"), align="g")]
        classes = [j for j in st["joueurs"] if j["j"] >= MIN_JOUEUR]
        autres = [j for j in st["joueurs"] if j["j"] < MIN_JOUEUR]
        if classes:
            r.tableau(cols, [ligne_joueur(j, i) for i, j in enumerate(classes, 1)])
        if autres:
            r.espace(8)
            r.section("Un seul double" if MIN_JOUEUR == 2 else f"Moins de {MIN_JOUEUR} doubles", f"{len(autres)} joueurs")
            r.tableau(cols, [ligne_joueur(j, "") for j in autres])
        r.pied(f"Tous les joueurs qui ont joué un double, quel que soit leur partenaire ; classés ceux qui en ont joué au moins "
               f"{MIN_JOUEUR}. Part. : partenaires différents. Meilleur partenaire : celui avec qui il a gagné le plus de doubles.")
        sorties.append((_enregistrer(r.image(), dossier, "doubles_joueurs.png"), "Doubles · meilleurs joueurs"))

    # Points pour le club (12/12/2026) : victoires en simple + victoires en double ; égalité : pourcentage de victoires
    pts = st.get("points") or []
    if pts:
        r = Rendu()
        nb_s = len(donnees.get("simples") or [])
        r.titre("Points pour le club", f"Saison {donnees['saison']} · {champs} · un point par partie gagnée, simple ou double · "
                                       f"{nb_s} simples et {t['j']} doubles · {_genere(donnees)}")
        cols = colonnes_egales([Col("#", 50), Col("Joueur", None, "g"), Col("Équipe", 120), Col("Points", 96), Col("Simples", 104),
                                Col("Doubles", 104), Col("Matchs", 90), Col("%V", 96)], LARGEUR - 2 * MARGE)
        lignes = [[C(x["rang"]), C(noms.get(x["licence"], "?"), gras=True, align="g"), C(", ".join(court(c) for c in x["equipes"][:2])),
                   C(x["points"], gras=True), C(f"{x['simples'][0]}-{x['simples'][1]}"), C(f"{x['doubles'][0]}-{x['doubles'][1]}"),
                   C(x["j"]), _pct_cellule(x["pct"])] for x in pts]
        r.tableau(cols, lignes)
        r.pied("Points : victoires en simple + victoires en double (V-D : victoires-défaites). À égalité de points, le "
               "pourcentage de victoires (victoires ÷ matchs joués) départage ; même rang si les deux sont égaux. Une victoire "
               "contre un adversaire absent compte : le point est pour le club.")
        sorties.append((_enregistrer(r.image(), dossier, "doubles_points_club.png"), "Points pour le club"))

    # Équipes
    r = Rendu()
    r.titre("Doubles · bilan de chaque équipe", sous)
    cols = colonnes_egales([Col("Équipe", 130, "g"), Col("J", 56), Col("V-D", 82), Col("%V", 96), Col("Double 1", 120),
                            Col("Double 2", 120), Col("Meilleure paire", None, "g")], LARGEUR - 2 * MARGE)
    lignes = []
    for e in st["equipes"]:
        a, b = (noms.get(x, "?") for x in e["meilleure_paire"].split("|"))
        pd = e["par_double"]
        lignes.append([C(e["court"], gras=True, align="g"), C(e["j"]), C(f"{e['v']}-{e['d']}"), _pct_cellule(e["pct"]),
                       C(f"{pd['1'][0]}/{pd['1'][1]}" if "1" in pd else "—"), C(f"{pd['2'][0]}/{pd['2'][1]}" if "2" in pd else "—"),
                       C(f"{a} / {b}", align="g")])
    r.tableau(cols, lignes)
    r.espace(10)
    r.section("Les rencontres selon les doubles", "victoires · nuls · défaites de l'équipe")
    cols2 = colonnes_egales([Col("Équipe", 130, "g"), Col("2 doubles gagnés", None), Col("1 sur 2", None), Col("0 sur 2", None)],
                            LARGEUR - 2 * MARGE)
    lignes2 = []
    for e in st["equipes"]:
        if not any(k in e["rencontres"] for k in ("2-0", "1-1", "0-2")):
            continue
        cel = lambda k: C("—") if k not in e["rencontres"] else C("{} V · {} N · {} D".format(*e["rencontres"][k]))
        lignes2.append([C(e["court"], gras=True, align="g"), cel("2-0"), cel("1-1"), cel("0-2")])
    if lignes2:
        r.tableau(cols2, lignes2)
    r.pied("Double 1 et double 2 : l'ordre de la feuille de match (gagnés / joués) ; les dames et les jeunes n'en jouent "
           "qu'un. Meilleure paire : dans l'équipe, au moins 2 doubles ensemble si possible.")
    sorties.append((_enregistrer(r.image(), dossier, "doubles_equipes.png"), "Doubles · bilan de chaque équipe"))
    return sorties
