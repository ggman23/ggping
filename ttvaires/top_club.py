"""« TOP CLUB » : le classement virtuel du club en une affiche à imprimer (A4 portrait, couleurs).

Demandé le 29/11/2026, sur le modèle d'une affiche fournie par le club : titre « TOP CLUB » entre deux
lauriers et deux raquettes, ruban rouge « Classement au JJ/MM/AAAA », podium (or, argent, bronze) pour les
trois premiers, puis tous les autres joueurs en trois colonnes, numérotés (« je suis le 35e joueur du
club »), avec leurs points virtuels ; les femmes en rose, les hommes en bleu. Imprimée en couleur et
affichée dans la salle chaque semaine.

Les valeurs sont celles du classement virtuel (virtuel.recuperer_virtuel), dans son ordre : mêmes points,
même arrondi (911,25 s'écrit 911,3). Les joueurs sans points virtuels n'y sont pas.

Deux façons de la faire (30/11) :
- avec le navigateur (Chrome, Chromium ou Edge, sans fenêtre) : gabarit_top_club.html, photographié en double
  résolution ; en haut, l'image de la salle choisie par le club (import/fond_top_club.png ou .jpg, envoyée chiffrée
  par le PC : elle n'est pas dans le dépôt, public), « TOP CLUB » entre deux lauriers, le logo du club dans
  chaque coin, le podium sur la salle, la liste en dessous. Sur GitHub, Chrome est déjà installé ; sur le PC,
  Edge ou Chrome sert s'il est là ;
- sinon (pas de navigateur ou pas d'image de la salle), dessinée ici avec Pillow : la première version, en secours.
Polices fournies avec l'outil (Lilita One pour le titre, Liberation Sans pour les noms).
"""

import base64
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

POLICES = Path(__file__).with_name("polices")
TITRE, GRAS = "LilitaOne-Regular.ttf", "LiberationSans-Bold.ttf"
F = 2                                   # suréchantillonnage
L, H = 1654, 2339                       # A4 portrait à 200 points par pouce
BLEU_NUIT, BLEU, BLEU_VIF = (6, 24, 74), (10, 52, 140), (25, 90, 210)
NOM_BLEU, NOM_ROSE = (12, 30, 78), (150, 16, 82)
PASTILLE_BLEUE, PASTILLE_ROSE = ((36, 92, 220), (13, 44, 140)), ((236, 64, 140), (178, 20, 94))
FOND_ROSE = (255, 214, 233)
OR, ARGENT, BRONZE = ((255, 226, 120), (214, 158, 30)), ((245, 247, 250), (150, 160, 172)), ((255, 178, 96), (196, 98, 26))
BRONZE_FONCE = {"or": (120, 78, 0), "argent": (70, 78, 90), "bronze": (110, 50, 6)}

_polices = {}


def police(nom, taille):
    cle = (nom, round(taille * F))
    if cle not in _polices:
        _polices[cle] = ImageFont.truetype(str(POLICES / nom), cle[1])
    return _polices[cle]


def largeur(texte, nom, taille):
    return police(nom, taille).getlength(texte) / F


def valeur(points):
    """« 1420,3 », « 977 » : une décimale au plus, arrondi au-dessus à la moitié (comme la FFTT), sans espace."""
    d = Decimal(str(points)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return (f"{d:.0f}" if d == d.to_integral_value() else f"{d:.1f}").replace(".", ",")


def nom_affiche(j):
    """« Prénom NOM »."""
    return " ".join(x for x in ((j.get("prenom") or "").strip(), (j.get("nom") or "").strip()) if x)


def _degrade(taille, haut, bas, vertical=True):
    """Image RGB en dégradé de deux couleurs."""
    w, h = taille
    n = h if vertical else w
    bande = Image.new("RGB", (1, n) if vertical else (n, 1))
    for i in range(n):
        t = i / max(1, n - 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(haut, bas))
        bande.putpixel((0, i) if vertical else (i, 0), c)
    return bande.resize((w, h))


def _masque_arrondi(taille, rayon):
    m = Image.new("L", taille, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, taille[0] - 1, taille[1] - 1], radius=rayon, fill=255)
    return m


def _coller_degrade(img, boite, couleurs, rayon, vertical=True):
    x0, y0, x1, y1 = [round(v * F) for v in boite]
    taille = (x1 - x0, y1 - y0)
    img.paste(_degrade(taille, *couleurs, vertical=vertical), (x0, y0), _masque_arrondi(taille, round(rayon * F)))


def _texte_calque(texte, nom, taille, couleur, contour=0, couleur_contour=None, penche=0.0, ombre=0):
    """Calque RGBA d'un texte (contour, penché comme une italique, ombre portée floue)."""
    p = police(nom, taille)
    g, h0, d, b = p.getbbox(texte, stroke_width=round(contour * F))
    marge = round((ombre * 3 + 6) * F)
    w, h = d - g + 2 * marge, b - h0 + 2 * marge
    calque = Image.new("RGBA", (w + round(abs(penche) * h), h), (0, 0, 0, 0))
    if ombre:
        o = Image.new("RGBA", calque.size, (0, 0, 0, 0))
        ImageDraw.Draw(o).text((marge - g + ombre * F, marge - h0 + ombre * F), texte, font=p, fill=(0, 10, 40, 170),
                               stroke_width=round(contour * F), stroke_fill=(0, 10, 40, 170))
        calque = Image.alpha_composite(calque, o.filter(ImageFilter.GaussianBlur(ombre * F * 0.8)))
    ImageDraw.Draw(calque).text((marge - g, marge - h0), texte, font=p, fill=couleur,
                                stroke_width=round(contour * F), stroke_fill=couleur_contour)
    if penche:
        calque = calque.transform(calque.size, Image.AFFINE, (1, penche, -penche * calque.size[1], 0, 1, 0), Image.BICUBIC)
    return calque, marge


def _poser(img, calque, x, y, ancre="lm", marge=0):
    """Pose un calque : x, y en points de l'image finale ; ancre l (gauche) / m (centre) / r (droite) puis m (milieu)."""
    w, h = calque.size
    px = round(x * F) - (0 if ancre[0] == "l" else w // 2 if ancre[0] == "m" else w) + (marge if ancre[0] == "l" else -marge if ancre[0] == "r" else 0)
    py = round(y * F) - h // 2
    img.alpha_composite(calque, (px, py))


# ---------------------------------------------------------------------------
# Décor
# ---------------------------------------------------------------------------

def _fond(img):
    fond = _degrade((L * F, H * F), (8, 30, 92), (4, 16, 52))
    img.paste(fond.convert("RGBA"))
    lumiere = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lumiere)
    cx = L * F / 2
    for i in range(-7, 8):  # rayons de projecteurs depuis le haut
        a = math.radians(90 + i * 9)
        d.polygon([(cx, -80 * F), (cx + math.cos(a - 0.05) * 3000 * F, math.sin(a - 0.05) * 3000 * F),
                   (cx + math.cos(a + 0.05) * 3000 * F, math.sin(a + 0.05) * 3000 * F)], fill=(120, 170, 255, 16))
    d.ellipse([cx - 700 * F, -500 * F, cx + 700 * F, 700 * F], fill=(60, 120, 255, 70))
    img.alpha_composite(lumiere.filter(ImageFilter.GaussianBlur(40 * F)))
    points = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(points)
    hasard = random.Random(7)
    for _ in range(90):  # petites lumières
        x, y, r = hasard.uniform(0, L), hasard.uniform(0, 760), hasard.uniform(2, 7)
        d.ellipse([(x - r) * F, (y - r) * F, (x + r) * F, (y + r) * F], fill=(200, 225, 255, hasard.randint(30, 110)))
    img.alpha_composite(points.filter(ImageFilter.GaussianBlur(2 * F)))


def _filet(img, y0, y1):
    """Le filet de la table derrière le podium : bande sombre, maillage clair, bande blanche en haut."""
    calque = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)
    d.rectangle([0, y0 * F, L * F, y1 * F], fill=(4, 14, 44, 150))
    pas = 22
    for x in range(0, L + pas, pas):
        d.line([(x * F, y0 * F), (x * F, y1 * F)], fill=(150, 190, 255, 60), width=F)
    for y in range(y0, y1, pas):
        d.line([(0, y * F), (L * F, y * F)], fill=(150, 190, 255, 60), width=F)
    d.rectangle([0, (y0 - 12) * F, L * F, y0 * F], fill=(235, 242, 255, 230))
    img.alpha_composite(calque)


def _raquette(img, cx, cy, angle, echelle=0.72):
    """Raquette rouge (palette, bord noir, manche en bois), tournée de `angle` degrés."""
    s = F * echelle
    w, h = round(300 * s), round(470 * s)
    r = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(r)
    d.rounded_rectangle([118 * s, 250 * s, 182 * s, 455 * s], radius=26 * s, fill=(196, 128, 62))     # manche
    for k in range(4):
        d.line([(124 + k * 16) * s, 262 * s, (124 + k * 16) * s, 445 * s], fill=(168, 100, 42), width=round(3 * s))
    d.ellipse([14 * s, 10 * s, 286 * s, 300 * s], fill=(20, 20, 24))                                    # bord
    d.ellipse([22 * s, 18 * s, 278 * s, 292 * s], fill=(200, 26, 34))                                   # plaque rouge
    reflet = Image.new("RGBA", r.size, (0, 0, 0, 0))                                                    # reflet doux
    ImageDraw.Draw(reflet).ellipse([56 * s, 40 * s, 200 * s, 160 * s], fill=(255, 120, 110, 150))
    r = Image.alpha_composite(r, reflet.filter(ImageFilter.GaussianBlur(18 * s)))
    ombre = Image.new("RGBA", r.size, (0, 0, 0, 0))
    ombre.putalpha(r.split()[3].point(lambda v: int(v * 0.45)))
    ombre = ombre.filter(ImageFilter.GaussianBlur(14 * s))
    r = r.rotate(angle, resample=Image.BICUBIC, expand=True)
    ombre = ombre.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = round(cx * F - r.width / 2), round(cy * F - r.height / 2)
    img.alpha_composite(ombre, (x + 10 * F, y + 14 * F))
    img.alpha_composite(r, (x, y))


def _balle(img, cx, cy, rayon):
    b = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    d.ellipse([(cx - rayon + 6) * F, (cy - rayon + 8) * F, (cx + rayon + 6) * F, (cy + rayon + 8) * F], fill=(0, 0, 20, 90))
    img.alpha_composite(b.filter(ImageFilter.GaussianBlur(6 * F)))
    d = ImageDraw.Draw(img)
    d.ellipse([(cx - rayon) * F, (cy - rayon) * F, (cx + rayon) * F, (cy + rayon) * F], fill=(236, 238, 242))
    d.ellipse([(cx - rayon * 0.75) * F, (cy - rayon * 0.8) * F, (cx + rayon * 0.35) * F, (cy + rayon * 0.2) * F], fill=(255, 255, 255))


def _laurier(img, cx, cy, rayon, sens):
    """Demi-couronne de laurier dorée : « ( » à gauche du titre (sens -1), « ) » à droite (sens 1), du bas vers le haut."""
    calque = Image.new("RGBA", img.size, (0, 0, 0, 0))
    feuille = Image.new("RGBA", (round(50 * F), round(20 * F)), (0, 0, 0, 0))
    fd = ImageDraw.Draw(feuille)
    fd.ellipse([0, 0, feuille.width - 1, feuille.height - 1], fill=(222, 166, 30))
    fd.ellipse([round(6 * F), round(3 * F), round(42 * F), round(10 * F)], fill=(252, 220, 110))
    angles = [250 - 140 * k / 10 for k in range(11)] if sens < 0 else [-70 + 140 * k / 10 for k in range(11)]
    pts = [(cx + rayon * math.cos(math.radians(a)), cy - rayon * math.sin(math.radians(a))) for a in angles]
    ImageDraw.Draw(calque).line([(x * F, y * F) for x, y in pts], fill=(176, 122, 14), width=round(5 * F), joint="curve")
    for k in range(len(pts) - 1):
        (x, y), (x2, y2) = pts[k], pts[k + 1]
        direction = math.degrees(math.atan2(-(y2 - y), x2 - x))  # vers le haut de la branche
        for cote in (-1, 1):
            angle = direction + cote * 38
            f = feuille.rotate(angle, resample=Image.BICUBIC, expand=True)
            ox = x + math.cos(math.radians(angle)) * 22
            oy = y - math.sin(math.radians(angle)) * 22
            calque.alpha_composite(f, (round(ox * F - f.width / 2), round(oy * F - f.height / 2)))
    (x, y), (x2, y2) = pts[-2], pts[-1]  # feuille du bout
    direction = math.degrees(math.atan2(-(y2 - y), x2 - x))
    f = feuille.rotate(direction, resample=Image.BICUBIC, expand=True)
    calque.alpha_composite(f, (round((x2 + math.cos(math.radians(direction)) * 20) * F - f.width / 2),
                               round((y2 - math.sin(math.radians(direction)) * 20) * F - f.height / 2)))
    ombre = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ombre.putalpha(calque.split()[3].point(lambda v: int(v * 0.5)))
    img.alpha_composite(ombre.filter(ImageFilter.GaussianBlur(5 * F)), (round(4 * F), round(6 * F)))
    img.alpha_composite(calque)


def _ruban(img, cx, cy, largeur_ruban, texte):
    """Ruban rouge aux bouts repliés, texte blanc penché."""
    d = ImageDraw.Draw(img)
    x0, x1, h = cx - largeur_ruban / 2, cx + largeur_ruban / 2, 92
    for sens in (-1, 1):  # bouts repliés
        bx = x0 - 40 if sens < 0 else x1 + 40
        ix = x0 + 30 if sens < 0 else x1 - 30
        d.polygon([(bx * F, (cy - h / 2 + 18) * F), (ix * F, (cy - h / 2 + 18) * F), (ix * F, (cy + h / 2 + 18) * F),
                   (bx * F, (cy + h / 2 + 18) * F), ((bx - sens * 30) * F, (cy + 18) * F)], fill=(140, 10, 22))
    d.polygon([(x0 * F, (cy - h / 2) * F), (x1 * F, (cy - h / 2) * F), ((x1 - 10) * F, (cy + h / 2) * F), ((x0 + 10) * F, (cy + h / 2) * F)],
              fill=(214, 28, 40))
    d.line([(x0 * F, (cy - h / 2 + 6) * F), (x1 * F, (cy - h / 2 + 6) * F)], fill=(240, 90, 90), width=3 * F)
    calque, _ = _texte_calque(texte, GRAS, 54, (255, 255, 255), penche=0.18, ombre=2)
    _poser(img, calque, cx, cy + 2, "mm")


def _medaille(img, cx, cy, rayon, rang, metal, couleurs):
    d = ImageDraw.Draw(img)
    for k, c in enumerate([(0, 40, 140), (255, 255, 255), (214, 28, 40)]):  # rubans bleu, blanc, rouge
        x = cx - 26 + k * 18
        d.polygon([(x * F, (cy + 20) * F), ((x + 18) * F, (cy + 20) * F), ((x + 14) * F, (cy + rayon + 46) * F),
                   ((x + 4) * F, (cy + rayon + 38) * F)], fill=c)
    _coller_degrade(img, (cx - rayon, cy - rayon, cx + rayon, cy + rayon), couleurs, rayon)
    d.ellipse([(cx - rayon) * F, (cy - rayon) * F, (cx + rayon) * F, (cy + rayon) * F], outline=BRONZE_FONCE[metal], width=4 * F)
    d.ellipse([(cx - rayon * 0.72) * F, (cy - rayon * 0.72) * F, (cx + rayon * 0.72) * F, (cy + rayon * 0.72) * F],
              outline=(255, 255, 255, 160), width=3 * F)
    calque, _ = _texte_calque(str(rang), TITRE, rayon * 1.15, BRONZE_FONCE[metal], contour=1.5, couleur_contour=(255, 245, 210))
    _poser(img, calque, cx, cy + 2, "mm")


def _pastille(img, x1, cy, texte, couleurs, hauteur, taille, largeur_min):
    """Valeur dans une pastille arrondie (bord droit en x1)."""
    w = max(largeur_min, largeur(texte, GRAS, taille) + hauteur * 0.9)
    _coller_degrade(img, (x1 - w, cy - hauteur / 2, x1, cy + hauteur / 2), couleurs, hauteur / 2)
    ImageDraw.Draw(img).text(((x1 - w / 2) * F, cy * F), texte, font=police(GRAS, taille), fill=(255, 255, 255), anchor="mm")


def _podium(img, y, rang, j, metal, couleurs):
    x0, x1, h = 300, 1354, 104
    ombre = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ombre).rounded_rectangle([(x0 + 8) * F, (y + 12) * F, (x1 + 8) * F, (y + h + 12) * F], radius=h / 2 * F,
                                            fill=(0, 6, 30, 140))
    img.alpha_composite(ombre.filter(ImageFilter.GaussianBlur(10 * F)))
    _coller_degrade(img, (x0, y, x1, y + h), couleurs, h / 2)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0 * F, y * F, x1 * F, (y + h) * F], radius=h / 2 * F, outline=(255, 255, 255), width=5 * F)
    reflet = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(reflet).rounded_rectangle([(x0 + 60) * F, (y + 12) * F, (x1 - 320) * F, (y + 34) * F], radius=11 * F,
                                             fill=(255, 255, 255, 110))
    img.alpha_composite(reflet.filter(ImageFilter.GaussianBlur(4 * F)))
    d = ImageDraw.Draw(img)
    _medaille(img, x0 + 10, y + h / 2, 70, rang, metal, couleurs)
    nom = nom_affiche(j)
    taille = 64
    while taille > 40 and largeur(nom, GRAS, taille) > 640:
        taille -= 1
    calque, marge = _texte_calque(nom, GRAS, taille, NOM_ROSE if j.get("sexe") == "F" else NOM_BLEU, penche=0.16)
    _poser(img, calque, x0 + 110, y + h / 2, "lm", marge)
    _pastille(img, x1 - 22, y + h / 2, valeur(j["virtuels"]), PASTILLE_ROSE if j.get("sexe") == "F" else PASTILLE_BLEUE, 76, 52, 240)


def _colonnes(img, joueurs, debut, y0, y1):
    """Les joueurs à partir du 4e, en trois colonnes (cadres blancs), numérotés."""
    n = len(joueurs)
    par_colonne = max(1, math.ceil(n / 3))
    marge, ecart = 26, 18
    larg = (L - 2 * marge - 2 * ecart) / 3
    pas = min(70, (y1 - y0 - 24) / par_colonne)
    taille = max(18, min(31, pas * 0.47))
    for c in range(3):
        groupe = joueurs[c * par_colonne:(c + 1) * par_colonne]
        if not groupe and c:
            continue
        x0 = marge + c * (larg + ecart)
        hauteur = 24 + par_colonne * pas
        lueur = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(lueur).rounded_rectangle([(x0 - 6) * F, (y0 - 6) * F, (x0 + larg + 6) * F, (y0 + hauteur + 6) * F],
                                                radius=22 * F, fill=(110, 170, 255, 150))
        img.alpha_composite(lueur.filter(ImageFilter.GaussianBlur(8 * F)))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x0 * F, y0 * F, (x0 + larg) * F, (y0 + hauteur) * F], radius=18 * F, fill=(255, 255, 255),
                            outline=(170, 200, 245), width=3 * F)
        for i, j in enumerate(groupe):
            rang = debut + c * par_colonne + i
            cy = y0 + 12 + pas * (i + 0.5)
            femme = j.get("sexe") == "F"
            if femme:
                d.rectangle([(x0 + 6) * F, (cy - pas / 2 + 2) * F, (x0 + larg - 6) * F, (cy + pas / 2 - 2) * F], fill=FOND_ROSE)
            if i < len(groupe) - 1:
                d.line([((x0 + 14) * F, (cy + pas / 2) * F), ((x0 + larg - 14) * F, (cy + pas / 2) * F)], fill=(214, 222, 236), width=F)
            couleur = NOM_ROSE if femme else NOM_BLEU
            d.text(((x0 + 62) * F, cy * F), f"{rang}.", font=police(GRAS, taille), fill=couleur, anchor="rm")
            texte_valeur = valeur(j["virtuels"])
            larg_pastille = max(largeur("0000,0", GRAS, taille), largeur(texte_valeur, GRAS, taille)) + pas * 0.68 * 0.9
            place = larg - 74 - larg_pastille - 26
            nom, t = nom_affiche(j), taille
            while t > taille * 0.72 and largeur(nom, GRAS, t) > place:
                t -= 0.5
            if largeur(nom, GRAS, t) > place and j.get("prenom"):  # très long : « P. NOM »
                nom = f"{j['prenom'][0]}. {j.get('nom') or ''}"
            while len(nom) > 4 and largeur(nom, GRAS, t) > place:
                nom = nom[:-2] + "…"
            d.text(((x0 + 74) * F, cy * F), nom, font=police(GRAS, t), fill=couleur, anchor="lm")
            _pastille(img, x0 + larg - 14, cy, texte_valeur, PASTILLE_ROSE if femme else PASTILLE_BLEUE, pas * 0.68, taille,
                      larg_pastille)


def _bas(img, texte):
    calque = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)
    for k, (c, decal) in enumerate((((214, 28, 40), 0), ((255, 255, 255), 18), ((0, 50, 160), 36))):
        pts = [(x * F, (H - 40 + decal + 26 * math.sin(x / L * math.pi * 1.2 + 0.3)) * F) for x in range(0, L + 20, 20)]
        d.polygon(pts + [(L * F, H * F), (0, H * F)], fill=c)
    img.alpha_composite(calque)
    ImageDraw.Draw(img).text((L / 2 * F, (H - 92) * F), texte, font=police(GRAS, 21), fill=(200, 215, 245), anchor="mm")


# ---------------------------------------------------------------------------
# Affiche
# ---------------------------------------------------------------------------

GABARIT = Path(__file__).with_name("gabarit_top_club.html")
LOGO_FOURNI = Path(__file__).with_name("logo_club.png")
# QR code à droite du titre (02/12/2026, à la place du second logo) : ouvre l'espace club du site de statistiques
# (copie Cloudflare, pour faire connaître le site ; mot de passe du club, d'où la légende « pour le mdp voir GG ou
# Titi »). Image faite une fois (segno, correction d'erreur M, version 3 : gros modules, facile à scanner imprimé) :
# la refaire si l'adresse change.
ADRESSE_QR = "https://ggping-pap.pages.dev/club/"
QR = Path(__file__).with_name("qr_top_club.png")
TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
NAVIGATEURS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
               "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
PIED = "points virtuels (estimation, toutes compétitions) · la situation mensuelle de la FFTT reste la seule officielle"


def navigateur():
    """Chrome, Chromium ou Edge (variable CHROME pour en imposer un), ou None."""
    noms = [os.environ.get("CHROME")] + [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                                                                    "chrome", "msedge")] + NAVIGATEURS
    return next((n for n in noms if n and Path(n).is_file()), None)


def _du_dossier_import(dossier_import, nom):
    """import/<nom>.png (ou .jpg...) ; aussi « <nom>.png.png » (Windows qui cache les extensions) ou « <nom> (1).jpg »."""
    if dossier_import and Path(dossier_import).is_dir():
        for f in sorted(Path(dossier_import).iterdir()):
            debut = f.name.lower().split(".")[0].split(" (")[0].strip()
            if f.is_file() and debut == nom and f.suffix.lower() in TYPES:
                return f
    return None


def fond_de_l_affiche(dossier_import=None):
    """Image de la salle en haut de l'affiche : import/fond_top_club.* (envoyée chiffrée par le PC), ou None."""
    return _du_dossier_import(dossier_import, "fond_top_club")


def _data_uri(chemin):
    return f"data:{TYPES.get(Path(chemin).suffix.lower(), 'application/octet-stream')};base64," + \
        base64.b64encode(Path(chemin).read_bytes()).decode("ascii")


def page_html(joueurs, jour, club, fond, logo):
    """La page de l'affiche, autonome (polices, images et données intégrées). joueurs : déjà triés."""
    ligne = lambda j: [nom_affiche(j), valeur(j["virtuels"]), j.get("sexe") == "F"]
    donnees = {"date": jour, "podium": [ligne(j) for j in joueurs[:3]], "joueurs": [ligne(j) for j in joueurs[3:]], "debut": 4,
               "pied": f"{club} · {PIED}"}
    return (GABARIT.read_text(encoding="utf-8")
            .replace("__POLICE_TITRE__", "data:font/ttf;base64," + base64.b64encode((POLICES / TITRE).read_bytes()).decode("ascii"))
            .replace("__POLICE_GRAS__", "data:font/ttf;base64," + base64.b64encode((POLICES / GRAS).read_bytes()).decode("ascii"))
            .replace("__FOND__", _data_uri(fond)).replace("__LOGO__", _data_uri(logo)).replace("__QR__", _data_uri(QR))
            .replace("__DONNEES__", json.dumps(donnees, ensure_ascii=False).replace("</", "<\\/")))


def photographier(html, chemin, programme):
    """Page photographiée par le navigateur sans fenêtre, en A4 double résolution (1654 x 2340). True si réussi."""
    print("  affiche Top club : image faite par le navigateur (quelques secondes)...", flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # Windows : fichier encore ouvert par le navigateur
        page, capture = Path(tmp) / "top_club.html", Path(tmp) / "capture.png"
        page.write_text(html, encoding="utf-8")
        # (pas de --user-data-dir : le mode sans fenêtre prend déjà un profil temporaire, et l'option le bloquait)
        commande = [programme, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    "--window-size=827,1170",
                    "--virtual-time-budget=10000", f"--screenshot={capture}", page.as_uri()]
        try:
            # sorties vers DEVNULL : les processus annexes du navigateur (crashpad...) gardent sinon les tubes ouverts
            subprocess.run(commande, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        except (OSError, subprocess.SubprocessError) as e:
            print(f"  ! affiche Top club : navigateur en erreur ({type(e).__name__})", flush=True)
            return False
        if not capture.exists():
            return False
        with Image.open(capture) as im:
            im = im.convert("RGB")
            if im.size != (L, H + 1) and im.size != (L, H):
                im = im.resize((L, round(L * 1170 / 827)), Image.LANCZOS)
            Path(chemin).parent.mkdir(parents=True, exist_ok=True)
            im.save(chemin, optimize=True)
        return True


def image_top_club(donnees, dossier_import, dossier):
    """Écrit top_club.png (affiche du classement virtuel). Renvoie [(chemin, titre)] (rien sans joueur classé)."""
    joueurs = [j for j in donnees.get("joueurs") or [] if j.get("virtuels") is not None]
    if not joueurs:
        return []
    joueurs.sort(key=lambda j: -j["virtuels"])  # le classement virtuel est déjà dans cet ordre (stable)
    quand = donnees.get("date_reference") or donnees.get("genere_le") or datetime.now().isoformat()
    jour = f"{quand[8:10]}/{quand[5:7]}/{quand[:4]}"
    club = (donnees.get("club") or {}).get("nom") or "CVTT VAIRES"
    chemin = Path(dossier) / "top_club.png"
    titre = f"Top club · classement au {jour} (affiche à imprimer)"
    programme, fond = navigateur(), fond_de_l_affiche(dossier_import)
    logo = _du_dossier_import(dossier_import, "logo_club") or LOGO_FOURNI
    if programme and fond:
        if photographier(page_html(joueurs, jour, club, fond, logo), chemin, programme):
            print(f"  affiche Top club : avec l'image de la salle (dossier import), {len(joueurs)} joueurs", flush=True)
            return [(chemin, titre)]
        print("  ! affiche Top club : le navigateur n'a pas fait l'image, version simple", flush=True)
    else:
        print("  affiche Top club : " + ("navigateur introuvable" if not programme else "pas d'image de la salle (import/fond_top_club.png)")
              + ", version simple", flush=True)
        if programme and dossier_import and Path(dossier_import).is_dir():  # pour comprendre (noms de fichiers seulement)
            fonds = [f.name for f in Path(dossier_import).iterdir() if f.name.lower().startswith("fond")]
            print(f"    fichiers « fond... » du dossier import : {', '.join(fonds) or 'aucun'}", flush=True)
    return _image_pillow(joueurs, jour, club, chemin, titre)


def _image_pillow(joueurs, jour, club, chemin, titre):
    """La première version de l'affiche, dessinée avec Pillow (secours, sans navigateur)."""
    img = Image.new("RGBA", (L * F, H * F))
    _fond(img)
    _filet(img, 470, 790)
    _raquette(img, 150, 210, 32)
    _raquette(img, L - 150, 210, -32)
    _balle(img, 262, 318, 26)
    _balle(img, L - 262, 318, 26)
    _laurier(img, L / 2 - 430, 205, 125, -1)
    _laurier(img, L / 2 + 430, 205, 125, 1)
    calque, _ = _texte_calque("TOP CLUB", TITRE, 185, (255, 255, 255), contour=5, couleur_contour=(10, 36, 110),
                              penche=0.12, ombre=8)
    _poser(img, calque, L / 2, 195, "mm")
    _ruban(img, L / 2, 372, 760, f"Classement au {jour}")
    for k, (metal, couleurs) in enumerate((("or", OR), ("argent", ARGENT), ("bronze", BRONZE))):
        if k < len(joueurs):
            _podium(img, 470 + k * 128, k + 1, joueurs[k], metal, couleurs)
    _colonnes(img, joueurs[3:], 4, 860, H - 130)
    _bas(img, f"{club} · {PIED}")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").resize((L, H), Image.LANCZOS).save(chemin, optimize=True)
    return [(chemin, titre)]
